import { useEffect, useRef, useState } from 'react'
import {
  checkBackendHealth,
  deleteDetection,
  fetchDatasetStatus,
  fetchDetections,
  fetchDetectionStats,
  fetchModelInfo,
  predictBatchImages,
  predictBuiltinSample,
  predictUploadedImage,
  predictWebcamBase64,
  reloadPythonModel,
} from './api'
import type {
  AlgorithmComparisonReport,
  BatchPredictionResponse,
  DatasetStatusResponse,
  ImagePredictionResult,
  ModelInfoResponse,
  PhoneDetectionDto,
  PhoneDetectionStats,
  SampleImageItem,
} from './api'

type MenuId = 'classify' | 'webcam' | 'batch' | 'history' | 'dashboard' | 'presentation'

const MENU_ITEMS: { id: MenuId; icon: string; label: string }[] = [
  { id: 'classify', icon: '🖼️', label: 'Phân loại Ảnh học Online' },
  { id: 'webcam', icon: '📷', label: 'Giám sát Webcam Realtime' },
  { id: 'batch', icon: '🗂️', label: 'Kiểm tra Hàng loạt' },
  { id: 'history', icon: '📋', label: 'Nhật ký Phát hiện' },
  { id: 'dashboard', icon: '📊', label: 'Thống kê & 4 Mô hình' },
  { id: 'presentation', icon: '🎓', label: 'Kịch bản Bảo vệ & Swagger' },
]

const PAGE_HEADERS: Record<MenuId, { title: string; description: string }> = {
  classify: {
    title: 'Phân loại ảnh phát hiện sử dụng điện thoại khi học online',
    description:
      'Tải ảnh lên hoặc chọn mẫu thử để thực thi trực tiếp quy trình OpenCV (Resize 128×128, Grayscale, Histogram Equalization, chuẩn hóa [0,1]) → Trích 2,164 đặc trưng (HOG + LBP + Color Histogram) → Đối chiếu 4 mô hình KNN, SVM, Logistic Regression, Random Forest.',
  },
  webcam: {
    title: 'Giám sát sử dụng điện thoại qua Webcam thời gian thực',
    description:
      'Thu nhận luồng hình ảnh từ camera trình duyệt, phân loại định kỳ "phone" (1) vs "no_phone" (0) và cảnh báo tức thì khi phát hiện học viên cầm điện thoại.',
  },
  batch: {
    title: 'Kiểm tra hàng loạt khung hình ca học / ca thi trực tuyến',
    description:
      'Tải lên nhiều ảnh cùng lúc để thống kê tỷ lệ vi phạm sử dụng điện thoại và xuất báo cáo CSV.',
  },
  history: {
    title: 'Nhật ký phát hiện sử dụng điện thoại',
    description:
      'Tra cứu, lọc theo trạng thái ("phone" / "no_phone"), xuất CSV và quản lý lịch sử lưu trữ qua ASP.NET Core 10 API & SQL Server.',
  },
  dashboard: {
    title: 'Đối sánh 4 Mô hình Học máy & Trạng thái Dataset',
    description:
      'Theo dõi tiến độ nạp bộ Online Proctoring System (9,865 ảnh, 6 class), ma trận nhầm lẫn (Confusion Matrix) và xếp hạng KNN, SVM, Logistic Regression, Random Forest theo 2 tiêu chí.',
  },
  presentation: {
    title: 'Kịch bản Thuyết trình 10 Mục & Sơ đồ Luồng Endpoint API',
    description:
      'Tổng hợp đầy đủ nội dung bảo vệ đồ án Nhận dạng mẫu, nguồn gốc dữ liệu, cách xây dựng 4 mô hình, sơ đồ luồng từng API và liên kết nhanh Swagger / Postman.',
  },
}

function formatPct(val?: number | null): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return '—'
  return `${(val * 100).toFixed(2)}%`
}

function formatDateTime(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString('vi-VN')
}

function LabelBadge({ label, cls }: { label?: string; cls?: number }) {
  const isPhone = cls === 1 || label === 'phone'
  return isPhone ? (
    <span className="badge-phone">⚠️ phone (1) — Có điện thoại</span>
  ) : (
    <span className="badge-nophone">✅ no_phone (0) — Hợp lệ</span>
  )
}

function ConfusionMatrixGrid({ report }: { report?: AlgorithmComparisonReport | null }) {
  if (!report || !report.confusion_matrices) {
    return (
      <div style={{ fontSize: 12.5, color: '#6b657b', padding: '8px 0' }}>
        Chưa có Confusion Matrix thực nghiệm. Hãy giải nén bộ <b>Online Proctoring System (9,865 ảnh)</b> vào{' '}
        <code>data/raw/</code> rồi chạy <code>python train_phone_model.py</code> (hoặc các Notebook <code>01..05</code>) và bấm{' '}
        <b>Nạp lại mô hình (.pkl)</b>.
      </div>
    )
  }

  const entries = Object.entries(report.confusion_matrices)
  return (
    <div className="cm-grid">
      {entries.map(([algo, cm]) => {
        const tn = cm?.[0]?.[0] ?? 0
        const fp = cm?.[0]?.[1] ?? 0
        const fn = cm?.[1]?.[0] ?? 0
        const tp = cm?.[1]?.[1] ?? 0
        const isWinner = report.winner === algo
        return (
          <div
            key={algo}
            className="cm-box"
            style={{ borderColor: isWinner ? '#10b981' : '#e4e0ec' }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
              <strong style={{ fontSize: 13 }}>{algo}</strong>
              {isWinner && (
                <span className="badge-nophone" style={{ fontSize: 10 }}>
                  🏆 Mô hình tốt nhất
                </span>
              )}
            </div>
            <table className="data-table" style={{ fontSize: 11.5 }}>
              <thead>
                <tr>
                  <th>Thực tế \ Dự đoán</th>
                  <th>no_phone (0)</th>
                  <th>phone (1)</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>
                    <b>no_phone (0)</b>
                  </td>
                  <td style={{ background: '#ecfdf5', fontWeight: 700 }}>TN = {tn}</td>
                  <td style={{ background: '#fff1f2' }}>FP = {fp}</td>
                </tr>
                <tr>
                  <td>
                    <b>phone (1)</b>
                  </td>
                  <td style={{ background: '#fff7ed' }}>FN = {fn}</td>
                  <td style={{ background: '#ecfdf5', fontWeight: 700 }}>TP = {tp}</td>
                </tr>
              </tbody>
            </table>
          </div>
        )
      })}
    </div>
  )
}

export default function App() {
  const [activeMenu, setActiveMenu] = useState<MenuId>('classify')
  const [modelInfo, setModelInfo] = useState<ModelInfoResponse | null>(null)
  const [datasetInfo, setDatasetInfo] = useState<DatasetStatusResponse | null>(null)
  const [backendOnline, setBackendOnline] = useState<boolean>(false)
  const [feedback, setFeedback] = useState<{ type: 'info' | 'ok' | 'err'; text: string } | null>(null)

  // Single classify state
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [studentCode, setStudentCode] = useState<string>('SV_3122410001')
  const [sessionName, setSessionName] = useState<string>('Học trực tuyến Phân tích & Nhận dạng mẫu')
  const [note, setNote] = useState<string>('')
  const [predicting, setPredicting] = useState<boolean>(false)
  const [singleResult, setSingleResult] = useState<ImagePredictionResult | null>(null)

  // Webcam state
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const timerRef = useRef<number | null>(null)
  const [webcamActive, setWebcamActive] = useState<boolean>(false)
  const [intervalMs, setIntervalMs] = useState<number>(1200)
  const [autoSaveViolation, setAutoSaveViolation] = useState<boolean>(true)
  const [webcamFrames, setWebcamFrames] = useState<number>(0)
  const [webcamAlerts, setWebcamAlerts] = useState<number>(0)
  const [webcamResult, setWebcamResult] = useState<ImagePredictionResult | null>(null)

  // Batch state
  const [batchFiles, setBatchFiles] = useState<File[]>([])
  const [batchLoading, setBatchLoading] = useState<boolean>(false)
  const [batchResult, setBatchResult] = useState<BatchPredictionResponse | null>(null)
  const [onlyViolations, setOnlyViolations] = useState<boolean>(false)

  // History & stats state
  const [historyItems, setHistoryItems] = useState<PhoneDetectionDto[]>([])
  const [historyFromBackend, setHistoryFromBackend] = useState<boolean>(true)
  const [searchTerm, setSearchTerm] = useState<string>('')
  const [filterLabel, setFilterLabel] = useState<string>('')
  const [dbStats, setDbStats] = useState<PhoneDetectionStats | null>(null)

  async function refreshSystemState() {
    try {
      const [mInfo, dInfo, bOk] = await Promise.all([
        fetchModelInfo(),
        fetchDatasetStatus(),
        checkBackendHealth(),
      ])
      setModelInfo(mInfo)
      setDatasetInfo(dInfo)
      setBackendOnline(bOk)
    } catch (err) {
      setFeedback({
        type: 'err',
        text: err instanceof Error ? err.message : 'Chưa kết nối được dịch vụ Python AI (cổng 5000).',
      })
    }
  }

  async function loadHistoryAndStats() {
    try {
      const [hist, st] = await Promise.all([
        fetchDetections(searchTerm || undefined, filterLabel || undefined),
        fetchDetectionStats(),
      ])
      setHistoryItems(hist.items)
      setHistoryFromBackend(hist.fromBackend)
      setDbStats(st)
    } catch {
      // Ignore transient errors on initial load
    }
  }

  useEffect(() => {
    void refreshSystemState()
    void loadHistoryAndStats()
    return () => {
      stopWebcamStream()
    }
  }, [])

  function stopWebcamStream() {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop())
      streamRef.current = null
    }
    setWebcamActive(false)
  }

  async function handleStartWebcam() {
    setFeedback(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play()
      }
      setWebcamFrames(0)
      setWebcamAlerts(0)
      setWebcamActive(true)
    } catch {
      setFeedback({
        type: 'err',
        text: 'Không mở được camera. Vui lòng cấp quyền truy cập Webcam trên trình duyệt.',
      })
    }
  }

  async function captureAndAnalyzeWebcamFrame(manualSave = false) {
    const video = videoRef.current
    if (!video || !video.videoWidth || !video.videoHeight) return

    const canvas = document.createElement('canvas')
    canvas.width = 320
    canvas.height = Math.round((video.videoHeight / video.videoWidth) * 320)
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
    const b64 = canvas.toDataURL('image/jpeg', 0.85)

    try {
      const preview = await predictWebcamBase64(
        b64,
        { studentCode, sessionName, note: 'Giám sát Webcam Realtime' },
        manualSave,
      )
      setWebcamResult(preview)
      setWebcamFrames((n) => n + 1)
      if (preview.phone_detected) {
        setWebcamAlerts((a) => a + 1)
        if (autoSaveViolation && !manualSave) {
          await predictWebcamBase64(
            b64,
            { studentCode, sessionName, note: 'Tự động lưu cảnh báo phát hiện điện thoại qua Webcam' },
            true,
          )
        }
      }
    } catch {
      // Ignore single frame drop
    }
  }

  useEffect(() => {
    if (!webcamActive) return
    timerRef.current = window.setInterval(() => {
      void captureAndAnalyzeWebcamFrame(false)
    }, intervalMs)
    return () => {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current)
        timerRef.current = null
      }
    }
  }, [webcamActive, intervalMs, autoSaveViolation, studentCode, sessionName])

  function handleFileChange(file: File | null) {
    setSelectedFile(file)
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    setPreviewUrl(file ? URL.createObjectURL(file) : null)
  }

  async function handleRunUpload(saveToDb: boolean) {
    if (!selectedFile) {
      setFeedback({ type: 'err', text: 'Hãy chọn một tệp ảnh từ máy tính hoặc bấm vào 1 trong 4 ảnh mẫu bên dưới!' })
      return
    }
    setPredicting(true)
    setFeedback(null)
    try {
      const res = await predictUploadedImage(selectedFile, { studentCode, sessionName, note }, saveToDb)
      setSingleResult(res)
      if (saveToDb) {
        await loadHistoryAndStats()
        setFeedback({
          type: 'ok',
          text: res.database_saved
            ? 'Đã phân loại ảnh và lưu bản ghi vào cơ sở dữ liệu (.NET 10 Backend).'
            : `Đã phân loại ảnh (${res.database_message || 'Lưu tạm trên bộ nhớ Python'}).`,
        })
      }
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi phân loại ảnh.' })
    } finally {
      setPredicting(false)
    }
  }

  async function handleRunSample(sample: SampleImageItem) {
    setPredicting(true)
    setFeedback(null)
    setPreviewUrl(`/python-api/samples/${encodeURIComponent(sample.filename)}/image`)
    try {
      const res = await predictBuiltinSample(sample.id, true)
      setSingleResult(res)
      await loadHistoryAndStats()
      setFeedback({ type: 'ok', text: `Đã chạy thử mẫu "${sample.label}" trên cả 4 mô hình!` })
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Không chạy được mẫu thử.' })
    } finally {
      setPredicting(false)
    }
  }

  async function handleRunBatch() {
    if (batchFiles.length === 0) {
      setFeedback({ type: 'err', text: 'Vui lòng chọn ít nhất 1 tệp ảnh để kiểm tra hàng loạt.' })
      return
    }
    setBatchLoading(true)
    setFeedback(null)
    try {
      const res = await predictBatchImages(batchFiles)
      setBatchResult(res)
      setFeedback({
        type: 'ok',
        text: `Đã phân loại xong ${res.valid_processed} ảnh: phát hiện ${res.summary.phone_detected_count} ảnh có điện thoại (${res.summary.phone_violation_rate_pct}%).`,
      })
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi xử lý hàng loạt.' })
    } finally {
      setBatchLoading(false)
    }
  }

  async function handleReloadModel() {
    setFeedback({ type: 'info', text: 'Đang nạp lại gói trọng số .pkl từ thư mục models/classification/...' })
    try {
      const res = await reloadPythonModel()
      await refreshSystemState()
      setFeedback({ type: res.model_ready ? 'ok' : 'info', text: res.message })
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Không nạp lại được mô hình.' })
    }
  }

  function exportBatchCsv() {
    if (!batchResult) return
    const header = ['STT', 'TenAnh', 'NhanDuDoan', 'MaLop', 'XacSuatPhone', 'DoTinCay', 'MoHinhChinh', 'ThoiGianMs']
    const rows = batchResult.items
      .filter((x) => !x.error)
      .map((x) => [
        x.index,
        `"${(x.image_name || '').replace(/"/g, '""')}"`,
        x.predicted_label,
        x.predicted_class,
        x.phone_probability,
        x.confidence_score,
        x.algorithm,
        x.processing_ms,
      ])
    const csv = '\uFEFF' + [header.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `bao_cao_kiem_tra_dien_thoai_${Date.now()}.csv`
    a.click()
  }

  function exportHistoryCsv() {
    if (historyItems.length === 0) return
    const header = ['ID', 'MaSV', 'CaHoc', 'Nguon', 'TenAnh', 'Nhan', 'XacSuatPhone', 'ThuatToan', 'ThoiGian']
    const rows = historyItems.map((x) => [
      x.detectionId,
      `"${(x.studentCode || '').replace(/"/g, '""')}"`,
      `"${(x.sessionName || '').replace(/"/g, '""')}"`,
      x.sourceType,
      `"${(x.imageName || '').replace(/"/g, '""')}"`,
      x.predictedLabel,
      x.phoneProbability,
      x.algorithm,
      `"${x.detectedAt}"`,
    ])
    const csv = '\uFEFF' + [header.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `lich_su_phat_hien_dien_thoai_${Date.now()}.csv`
    a.click()
  }

  const report = modelInfo?.algorithm_comparison
  const headerInfo = PAGE_HEADERS[activeMenu]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">NDDT</div>
          <div>
            <div className="brand-name">OnlineProctor ML</div>
            <div className="brand-subtitle">HOG + LBP + Color • 4 Models</div>
          </div>
        </div>

        <div className="sidebar-section-title">CHỨC NĂNG HỆ THỐNG</div>
        <nav className="sidebar-menu">
          {MENU_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`menu-item ${activeMenu === item.id ? 'active' : ''}`}
              onClick={() => {
                if (item.id !== 'webcam' && webcamActive) stopWebcamStream()
                if (item.id === 'history' || item.id === 'dashboard') void loadHistoryAndStats()
                setActiveMenu(item.id)
              }}
            >
              <span className="menu-icon">{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="data-note">
            <b>Dataset:</b> Online Proctoring System (~9,865 ảnh, 6 class → gán nhãn <code>phone=1</code> /{' '}
            <code>no_phone=0</code>). Đặc trưng: <b>2,164 chiều</b>.
          </div>
          <div className="sidebar-version">Nhánh NDDT • Phân tích & Nhận dạng mẫu</div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <div className="breadcrumb">OnlineProctor ML / {MENU_ITEMS.find((m) => m.id === activeMenu)?.label}</div>
            <h1>{headerInfo.title}</h1>
            <p className="page-description">{headerInfo.description}</p>
          </div>

          <div className="topbar-actions">
            <span className={`status-pill ${modelInfo?.model_ready ? 'ok' : 'warn'}`}>
              <span className="dot" />
              {modelInfo?.model_ready
                ? `Trained ML (${modelInfo.winner})`
                : 'Chế độ chờ Dataset (Demo Baseline)'}
            </span>
            <span className={`status-pill ${backendOnline ? 'ok' : 'warn'}`}>
              <span className="dot" />
              {backendOnline ? '.NET 10 API: Online' : '.NET 10 API: Chưa bật'}
            </span>
            <button type="button" className="secondary-button" onClick={() => void handleReloadModel()}>
              🔄 Nạp lại mô hình (.pkl)
            </button>
          </div>
        </header>

        {feedback && (
          <div
            style={{
              marginBottom: 16,
              padding: '11px 14px',
              borderRadius: 7,
              fontSize: 12.5,
              border: '1px solid',
              borderColor:
                feedback.type === 'err' ? '#fecaca' : feedback.type === 'ok' ? '#bbf7d0' : '#ddd6fe',
              background:
                feedback.type === 'err' ? '#fef2f2' : feedback.type === 'ok' ? '#f0fdf4' : '#f5f3ff',
              color: feedback.type === 'err' ? '#991b1b' : feedback.type === 'ok' ? '#166534' : '#5b21b6',
            }}
          >
            {feedback.text}
          </div>
        )}

        {/* TAB 1: SINGLE IMAGE CLASSIFICATION */}
        {activeMenu === 'classify' && (
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.05fr) minmax(0, 1.35fr)', gap: 18 }}>
            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>1. Tải ảnh khung hình học Online hoặc chọn mẫu</h3>

              <div style={{ marginBottom: 12 }}>
                <input
                  type="file"
                  accept="image/*"
                  className="input-field"
                  onChange={(e) => handleFileChange(e.target.files?.[0] ?? null)}
                />
              </div>

              {previewUrl && (
                <div style={{ marginBottom: 12, textAlign: 'center' }}>
                  <img
                    src={previewUrl}
                    alt="Preview"
                    style={{
                      maxHeight: 210,
                      maxWidth: '100%',
                      borderRadius: 8,
                      border: '1px solid #ded9e8',
                    }}
                  />
                </div>
              )}

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 10 }}>
                <div>
                  <label style={{ fontSize: 11.5, fontWeight: 600 }}>Mã sinh viên</label>
                  <input
                    className="input-field"
                    value={studentCode}
                    onChange={(e) => setStudentCode(e.target.value)}
                    placeholder="VD: SV_3122410001"
                  />
                </div>
                <div>
                  <label style={{ fontSize: 11.5, fontWeight: 600 }}>Ca học / Ca thi</label>
                  <input
                    className="input-field"
                    value={sessionName}
                    onChange={(e) => setSessionName(e.target.value)}
                    placeholder="VD: Thi Online Phòng 2"
                  />
                </div>
              </div>

              <div style={{ marginBottom: 14 }}>
                <label style={{ fontSize: 11.5, fontWeight: 600 }}>Ghi chú</label>
                <input
                  className="input-field"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Ghi chú tùy chọn..."
                />
              </div>

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 18 }}>
                <button
                  type="button"
                  className="primary-button"
                  disabled={predicting}
                  onClick={() => void handleRunUpload(true)}
                >
                  {predicting ? 'Đang xử lý...' : '🔍 Phân loại & Lưu lịch sử'}
                </button>
                <button
                  type="button"
                  className="secondary-button"
                  disabled={predicting}
                  onClick={() => void handleRunUpload(false)}
                >
                  ⚡ Kiểm tra nhanh (Không lưu DB)
                </button>
              </div>

              <div style={{ borderTop: '1px solid #ece8f3', paddingTop: 12 }}>
                <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 8, color: '#4d4463' }}>
                  Hoặc bấm chọn nhanh 1 trong 4 ảnh mẫu tích hợp sẵn:
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                  {(datasetInfo?.samples || []).map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      className="secondary-button"
                      style={{ justifyContent: 'flex-start', textAlign: 'left', fontSize: 11.5, padding: '7px 10px' }}
                      disabled={predicting}
                      onClick={() => void handleRunSample(s)}
                    >
                      {s.expected_class === 'phone' ? '📱' : '💻'} {s.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div className="panel">
                <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>2. Kết quả Nhận dạng & Đối chiếu 4 Thuật toán</h3>
                {!singleResult ? (
                  <div style={{ color: '#787287', fontSize: 13, padding: '18px 0' }}>
                    Hãy tải một ảnh lên hoặc bấm chọn 1 ảnh mẫu bên trái để xem kết quả phân loại, các bước tiền xử lý
                    OpenCV và bảng đối sánh 4 thuật toán.
                  </div>
                ) : (
                  <>
                    <div
                      style={{
                        padding: 14,
                        borderRadius: 8,
                        marginBottom: 14,
                        border: '1px solid',
                        borderColor: singleResult.phone_detected ? '#fca5a5' : '#86efac',
                        background: singleResult.phone_detected ? '#fef2f2' : '#f0fdf4',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: 10,
                      }}
                    >
                      <div>
                        <div style={{ fontSize: 11.5, color: '#585268', marginBottom: 4 }}>
                          Mô hình chính: <b>{singleResult.algorithm_label}</b> ({singleResult.processing_ms} ms)
                        </div>
                        <div
                          style={{
                            fontSize: 18,
                            fontWeight: 800,
                            color: singleResult.phone_detected ? '#b91c1c' : '#15803d',
                          }}
                        >
                          {singleResult.phone_detected
                            ? '⚠️ PHÁT HIỆN SỬ DỤNG ĐIỆN THOẠI — Nhãn: "phone" (1)'
                            : '✅ KHÔNG SỬ DỤNG ĐIỆN THOẠI — Nhãn: "no_phone" (0)'}
                        </div>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        <div style={{ fontSize: 11, color: '#5d576b' }}>Xác suất lớp phone (1)</div>
                        <div style={{ fontSize: 22, fontWeight: 800 }}>
                          {formatPct(singleResult.phone_probability)}
                        </div>
                      </div>
                    </div>

                    {singleResult.preprocessing_stages && (
                      <div style={{ marginBottom: 14 }}>
                        <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 8 }}>
                          Bước 2 — Trực quan hóa Tiền xử lý OpenCV (128×128 • Grayscale • EqualizeHist • Gradient):
                        </div>
                        <div className="stage-grid">
                          <div className="stage-card">
                            <img src={singleResult.preprocessing_stages.resized_128} alt="Resized 128x128" />
                            <span>1. Resize 128×128</span>
                          </div>
                          <div className="stage-card">
                            <img src={singleResult.preprocessing_stages.grayscale} alt="Grayscale" />
                            <span>2. Grayscale</span>
                          </div>
                          <div className="stage-card">
                            <img src={singleResult.preprocessing_stages.equalized_hist} alt="Histogram Equalized" />
                            <span>3. Cân bằng Histogram</span>
                          </div>
                          <div className="stage-card">
                            <img src={singleResult.preprocessing_stages.hog_gradient_preview} alt="Gradient HOG" />
                            <span>4. Biên Gradient (HOG)</span>
                          </div>
                        </div>
                      </div>
                    )}

                    <div
                      style={{
                        padding: '10px 12px',
                        borderRadius: 7,
                        background: '#f8f7fc',
                        border: '1px solid #e6e1f0',
                        fontSize: 12,
                        marginBottom: 14,
                      }}
                    >
                      <b>Bước 3 — Vector đặc trưng hợp nhất ({singleResult.feature_breakdown.total_dimension} chiều):</b>{' '}
                      HOG Hình dạng = <code>{singleResult.feature_breakdown.hog_dim}</code> chiều (
                      {singleResult.feature_breakdown.hog_energy_pct}% năng lượng L2) • LBP Texture ={' '}
                      <code>{singleResult.feature_breakdown.lbp_dim}</code> chiều (
                      {singleResult.feature_breakdown.lbp_energy_pct}%) • Color Histogram ={' '}
                      <code>{singleResult.feature_breakdown.color_dim}</code> chiều (
                      {singleResult.feature_breakdown.color_energy_pct}%)
                    </div>

                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Thuật toán Phân loại</th>
                          <th>Kết quả dự đoán</th>
                          <th>Xác suất phone (1)</th>
                          <th>Độ tin cậy</th>
                          <th>F1 Holdout</th>
                        </tr>
                      </thead>
                      <tbody>
                        {singleResult.comparisons.map((row) => (
                          <tr key={row.algorithm_key} className={row.is_primary ? 'winner-row' : ''}>
                            <td>
                              <b>{row.algorithm_label}</b> {row.is_primary && '⭐'}
                            </td>
                            <td>
                              <LabelBadge label={row.predicted_label} cls={row.predicted_class} />
                            </td>
                            <td>{formatPct(row.phone_probability)}</td>
                            <td>{formatPct(row.confidence_score)}</td>
                            <td>{row.f1_score != null ? formatPct(row.f1_score) : 'Chờ train'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB 2: WEBCAM REALTIME */}
        {activeMenu === 'webcam' && (
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.15fr) minmax(0, 1fr)', gap: 18 }}>
            <div className="panel">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                <h3 style={{ margin: 0, fontSize: 15 }}>Luồng Camera Giám sát Học trực tuyến</h3>
                <div style={{ display: 'flex', gap: 8 }}>
                  {!webcamActive ? (
                    <button type="button" className="primary-button" onClick={() => void handleStartWebcam()}>
                      ▶️ Bắt đầu Giám sát Webcam
                    </button>
                  ) : (
                    <button type="button" className="danger-button" onClick={stopWebcamStream}>
                      ⏹️ Dừng Camera
                    </button>
                  )}
                </div>
              </div>

              <div
                style={{
                  background: '#191624',
                  borderRadius: 9,
                  overflow: 'hidden',
                  minHeight: 300,
                  display: 'grid',
                  placeItems: 'center',
                  position: 'relative',
                }}
              >
                <video
                  ref={videoRef}
                  muted
                  playsInline
                  style={{ width: '100%', maxHeight: 380, display: webcamActive ? 'block' : 'none' }}
                />
                {!webcamActive && (
                  <div style={{ color: '#cbc5db', fontSize: 13, padding: 24, textAlign: 'center' }}>
                    Nhấn <b>"Bắt đầu Giám sát Webcam"</b> để mở camera trình duyệt và kiểm tra phát hiện điện thoại theo
                    thời gian thực.
                  </div>
                )}
              </div>

              <div
                style={{
                  marginTop: 12,
                  display: 'flex',
                  gap: 14,
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                }}
              >
                <label style={{ fontSize: 12 }}>
                  Chu kỳ quét:{' '}
                  <select
                    value={intervalMs}
                    onChange={(e) => setIntervalMs(Number(e.target.value))}
                    className="input-field"
                    style={{ width: 'auto', display: 'inline-block' }}
                  >
                    <option value={800}>0.8 giây / khung hình</option>
                    <option value={1200}>1.2 giây / khung hình</option>
                    <option value={2000}>2.0 giây / khung hình</option>
                  </select>
                </label>

                <label style={{ fontSize: 12, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <input
                    type="checkbox"
                    checked={autoSaveViolation}
                    onChange={(e) => setAutoSaveViolation(e.target.checked)}
                  />
                  Tự động lưu lịch sử khi phát hiện điện thoại
                </label>

                <button
                  type="button"
                  className="secondary-button"
                  disabled={!webcamActive}
                  onClick={() => void captureAndAnalyzeWebcamFrame(true)}
                >
                  📸 Chụp & Lưu ngay
                </button>
              </div>
            </div>

            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>Trạng thái Phân tích Thời gian thực</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10, marginBottom: 14 }}>
                <div className="stat-card">
                  <div className="stat-title">Khung hình đã quét</div>
                  <div className="stat-value">{webcamFrames}</div>
                </div>
                <div className="stat-card">
                  <div className="stat-title">Cảnh báo Điện thoại</div>
                  <div className="stat-value" style={{ color: '#dc2626' }}>
                    {webcamAlerts}
                  </div>
                </div>
                <div className="stat-card">
                  <div className="stat-title">Độ trễ xử lý</div>
                  <div className="stat-value">{webcamResult ? `${webcamResult.processing_ms} ms` : '—'}</div>
                </div>
              </div>

              {webcamResult ? (
                <>
                  <div
                    style={{
                      padding: 14,
                      borderRadius: 8,
                      marginBottom: 14,
                      background: webcamResult.phone_detected ? '#fef2f2' : '#f0fdf4',
                      border: `1px solid ${webcamResult.phone_detected ? '#fca5a5' : '#86efac'}`,
                    }}
                  >
                    <LabelBadge label={webcamResult.predicted_label} cls={webcamResult.predicted_class} />
                    <div style={{ marginTop: 8, fontSize: 13 }}>
                      Xác suất sử dụng điện thoại: <b>{formatPct(webcamResult.phone_probability)}</b> ({webcamResult.algorithm_label})
                    </div>
                  </div>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Mô hình</th>
                        <th>Nhãn</th>
                        <th>Xác suất phone</th>
                      </tr>
                    </thead>
                    <tbody>
                      {webcamResult.comparisons.map((c) => (
                        <tr key={c.algorithm_key}>
                          <td>{c.algorithm_label}</td>
                          <td>
                            <LabelBadge label={c.predicted_label} cls={c.predicted_class} />
                          </td>
                          <td>{formatPct(c.phone_probability)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              ) : (
                <div style={{ fontSize: 13, color: '#787287' }}>Chưa có khung hình nào được phân tích.</div>
              )}
            </div>
          </div>
        )}

        {/* TAB 3: BATCH CLASSIFICATION */}
        {activeMenu === 'batch' && (
          <div className="panel">
            <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap', marginBottom: 16 }}>
              <input
                type="file"
                accept="image/*"
                multiple
                className="input-field"
                style={{ maxWidth: 380 }}
                onChange={(e) => setBatchFiles(Array.from(e.target.files || []))}
              />
              <button
                type="button"
                className="primary-button"
                disabled={batchLoading}
                onClick={() => void handleRunBatch()}
              >
                {batchLoading ? 'Đang chấm hàng loạt...' : `🚀 Phân loại ${batchFiles.length || ''} ảnh`}
              </button>
              {batchResult && (
                <>
                  <label style={{ fontSize: 12.5, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                    <input
                      type="checkbox"
                      checked={onlyViolations}
                      onChange={(e) => setOnlyViolations(e.target.checked)}
                    />
                    Chỉ hiển thị ảnh vi phạm (phone = 1)
                  </label>
                  <button type="button" className="secondary-button" onClick={exportBatchCsv}>
                    📥 Xuất Báo cáo CSV
                  </button>
                </>
              )}
            </div>

            {batchResult && (
              <>
                <div className="stats-grid">
                  <div className="stat-card">
                    <div className="stat-title">Tổng ảnh xử lý</div>
                    <div className="stat-value">{batchResult.valid_processed}</div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-title">Phát hiện phone (1)</div>
                    <div className="stat-value" style={{ color: '#dc2626' }}>
                      {batchResult.summary.phone_detected_count}
                    </div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-title">Hợp lệ no_phone (0)</div>
                    <div className="stat-value" style={{ color: '#059669' }}>
                      {batchResult.summary.no_phone_count}
                    </div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-title">Tỷ lệ dùng điện thoại</div>
                    <div className="stat-value">{batchResult.summary.phone_violation_rate_pct}%</div>
                  </div>
                </div>

                <table className="data-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Tên tệp ảnh</th>
                      <th>Kết quả</th>
                      <th>Xác suất phone (1)</th>
                      <th>Độ tin cậy</th>
                      <th>Thuật toán chính</th>
                      <th>Thời gian</th>
                    </tr>
                  </thead>
                  <tbody>
                    {batchResult.items
                      .filter((x) => !onlyViolations || x.predicted_class === 1)
                      .map((item) => (
                        <tr key={item.index}>
                          <td>{item.index}</td>
                          <td>
                            <b>{item.image_name}</b>
                          </td>
                          <td>
                            {item.error ? (
                              <span style={{ color: '#dc2626' }}>Lỗi: {item.error}</span>
                            ) : (
                              <LabelBadge label={item.predicted_label} cls={item.predicted_class} />
                            )}
                          </td>
                          <td>{formatPct(item.phone_probability)}</td>
                          <td>{formatPct(item.confidence_score)}</td>
                          <td>{item.algorithm || '—'}</td>
                          <td>{item.processing_ms != null ? `${item.processing_ms} ms` : '—'}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </>
            )}
          </div>
        )}

        {/* TAB 4: DETECTION HISTORY */}
        {activeMenu === 'history' && (
          <div className="panel">
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                gap: 12,
                flexWrap: 'wrap',
                marginBottom: 14,
              }}
            >
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <input
                  className="input-field"
                  style={{ width: 240 }}
                  placeholder="Tìm mã SV, ca học, tên ảnh..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                />
                <select
                  className="input-field"
                  style={{ width: 190 }}
                  value={filterLabel}
                  onChange={(e) => setFilterLabel(e.target.value)}
                >
                  <option value="">Tất cả trạng thái</option>
                  <option value="phone">⚠️ phone (1) — Vi phạm</option>
                  <option value="no_phone">✅ no_phone (0) — Hợp lệ</option>
                </select>
                <button type="button" className="primary-button" onClick={() => void loadHistoryAndStats()}>
                  Lọc dữ liệu
                </button>
              </div>

              <div style={{ display: 'flex', gap: 8 }}>
                <span className="status-pill">
                  Nguồn: {historyFromBackend ? '.NET 10 (SQL Server / JSON Fallback)' : 'Python RAM History'}
                </span>
                <button type="button" className="secondary-button" onClick={exportHistoryCsv}>
                  📥 Xuất CSV
                </button>
              </div>
            </div>

            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Mã SV / Ca học</th>
                  <th>Nguồn & Ảnh</th>
                  <th>Nhãn phân loại</th>
                  <th>Xác suất phone</th>
                  <th>Thuật toán</th>
                  <th>Thời điểm</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {historyItems.length === 0 ? (
                  <tr>
                    <td colSpan={8} style={{ textAlign: 'center', color: '#787287', padding: 22 }}>
                      Chưa có bản ghi lịch sử nào.
                    </td>
                  </tr>
                ) : (
                  historyItems.map((row) => (
                    <tr key={row.detectionId}>
                      <td>#{row.detectionId}</td>
                      <td>
                        <div>
                          <b>{row.studentCode || 'Ẩn danh'}</b>
                        </div>
                        <div style={{ fontSize: 11, color: '#787287' }}>{row.sessionName || '—'}</div>
                      </td>
                      <td>
                        <div>{row.imageName || 'frame.jpg'}</div>
                        <div style={{ fontSize: 11, color: '#787287' }}>{row.sourceType}</div>
                      </td>
                      <td>
                        <LabelBadge label={row.predictedLabel} cls={row.predictedClass} />
                      </td>
                      <td>{formatPct(row.phoneProbability)}</td>
                      <td>{row.algorithm}</td>
                      <td>{formatDateTime(row.detectedAt)}</td>
                      <td>
                        {historyFromBackend && (
                          <button
                            type="button"
                            className="secondary-button"
                            style={{ padding: '4px 8px', minHeight: 28, fontSize: 11 }}
                            onClick={async () => {
                              await deleteDetection(row.detectionId)
                              await loadHistoryAndStats()
                            }}
                          >
                            Xóa
                          </button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* TAB 5: DASHBOARD & 4 MODELS COMPARISON */}
        {activeMenu === 'dashboard' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-title">Ảnh Dataset (data/raw)</div>
                <div className="stat-value">{datasetInfo?.dataset.total_images ?? 0}</div>
                <div className="stat-sub">
                  phone: {datasetInfo?.dataset.phone_count ?? 0} • no_phone: {datasetInfo?.dataset.no_phone_count ?? 0}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-title">Vector Đặc trưng</div>
                <div className="stat-value">2,164 chiều</div>
                <div className="stat-sub">HOG 1764 + LBP 256 + Color 144</div>
              </div>
              <div className="stat-card">
                <div className="stat-title">Mô hình Chiến thắng</div>
                <div className="stat-value" style={{ fontSize: 18 }}>
                  {report?.winner || modelInfo?.winner || 'SVMClassifier'}
                </div>
                <div className="stat-sub">Đánh giá theo 2 tiêu chí (F1 & Tốc độ)</div>
              </div>
              <div className="stat-card">
                <div className="stat-title">Tổng lượt Kiểm tra</div>
                <div className="stat-value">{dbStats?.totalDetections ?? historyItems.length}</div>
                <div className="stat-sub">
                  Vi phạm điện thoại: {dbStats ? `${dbStats.violationRatePct}%` : '—'}
                </div>
              </div>
            </div>

            <div className="panel">
              <h3 style={{ margin: '0 0 10px', fontSize: 15 }}>
                Bảng Đối sánh Thực nghiệm 4 Mô hình Phân loại (80% Train / 20% Test)
              </h3>
              {!report ? (
                <div style={{ fontSize: 13, color: '#5c556d', lineHeight: 1.6 }}>
                  Hệ thống đang sẵn sàng ở chế độ <b>Demo Baseline</b>. Khi bạn chép bộ dữ liệu{' '}
                  <b>Online Proctoring System (9,865 ảnh, 6 class)</b> vào thư mục <code>data/raw/</code>, hãy chạy lệnh{' '}
                  <code>python train_phone_model.py</code> (hoặc chạy lần lượt các Notebook trong{' '}
                  <code>notebooks/00_eda_preprocessing</code> → <code>05_model_comparison</code>), sau đó bấm nút{' '}
                  <b>"Nạp lại mô hình (.pkl)"</b> ở góc trên bên phải để hiển thị đầy đủ chỉ số thực nghiệm tại đây!
                </div>
              ) : (
                <>
                  <table className="data-table" style={{ marginBottom: 14 }}>
                    <thead>
                      <tr>
                        <th>Mô hình (Thư mục riêng)</th>
                        <th>Accuracy</th>
                        <th>Precision</th>
                        <th>Recall (phone=1)</th>
                        <th>F1-score</th>
                        <th>ROC-AUC</th>
                        <th>5-Fold CV F1</th>
                        <th>Tốc độ (ms/ảnh)</th>
                        <th>Điểm 2 Tiêu chí</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(report.holdout_metrics).map(([algo, m]) => {
                        const cv = report.cross_validation?.summary?.[algo]
                        const rk = report.two_criteria_ranking?.scores?.[algo]
                        const isWin = report.winner === algo
                        return (
                          <tr key={algo} className={isWin ? 'winner-row' : ''}>
                            <td>
                              <b>{algo}</b> {isWin && '🏆'}
                            </td>
                            <td>{formatPct(m.accuracy)}</td>
                            <td>{formatPct(m.precision)}</td>
                            <td>{formatPct(m.recall)}</td>
                            <td>
                              <b>{formatPct(m.f1_score)}</b>
                            </td>
                            <td>{formatPct(m.roc_auc)}</td>
                            <td>{cv ? `${formatPct(cv.f1_mean)} ± ${(cv.f1_std * 100).toFixed(1)}%` : '—'}</td>
                            <td>{m.ms_per_sample} ms</td>
                            <td>
                              <b>{rk ? rk.composite_score.toFixed(4) : '—'}</b>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>

                  {report.two_criteria_ranking && (
                    <div
                      style={{
                        padding: 12,
                        borderRadius: 7,
                        background: '#f0fdf4',
                        border: '1px solid #bbf7d0',
                        fontSize: 12.5,
                      }}
                    >
                      <b>Giải thích chọn mô hình tốt nhất ({report.winner}) dựa trên 2 tiêu chí:</b>
                      <div>• Tiêu chí 1: {report.two_criteria_ranking.criteria_description.criterion_1}</div>
                      <div>• Tiêu chí 2: {report.two_criteria_ranking.criteria_description.criterion_2}</div>
                    </div>
                  )}
                </>
              )}
            </div>

            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>Ma trận Nhầm lẫn (Confusion Matrix) của 4 Mô hình</h3>
              <ConfusionMatrixGrid report={report} />
            </div>
          </div>
        )}

        {/* TAB 6: PRESENTATION GUIDE & SWAGGER */}
        {activeMenu === 'presentation' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="panel" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 15 }}>Tài liệu API Tương tác (Swagger UI & Postman)</h3>
                <div style={{ fontSize: 12.5, color: '#6b657b', marginTop: 4 }}>
                  Dùng trực tiếp cho <b>Mục 6 (Review Endpoint API)</b> khi thuyết trình trước giảng viên. File Postman:{' '}
                  <code>postman/OnlineProctor_PhoneDetection.postman_collection.json</code>
                </div>
              </div>
              <div style={{ display: 'flex', gap: 10 }}>
                <a
                  href="http://127.0.0.1:5000/swagger"
                  target="_blank"
                  rel="noreferrer"
                  className="primary-button"
                >
                  🐍 Mở Python AI Swagger (5000)
                </a>
                <a
                  href="http://127.0.0.1:5049/swagger"
                  target="_blank"
                  rel="noreferrer"
                  className="secondary-button"
                >
                  🟣 Mở .NET 10 Swagger Kép (5049)
                </a>
              </div>
            </div>

            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>
                Tóm tắt Trả lời 10 Mục Kịch bản Bảo vệ Đồ án (Chi tiết đầy đủ trong <code>docs/KICH_BAN_THUYET_TRINH_VA_LUONG_API.md</code>)
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, fontSize: 12.5, lineHeight: 1.55 }}>
                <div className="cm-box">
                  <b>1–3. Bài toán, Bối cảnh & Lợi ích:</b> Phân loại ảnh nhị phân phát hiện sinh viên sử dụng điện thoại khi
                  học/thi trực tuyến (<code>phone=1</code> vs <code>no_phone=0</code>). Giúp giám thị/giảng viên tự động
                  giám sát hàng trăm ô webcam trên Zoom/LMS, chạy siêu nhẹ trên CPU nhờ đặc trưng <code>HOG + LBP + Color</code>.
                </div>
                <div className="cm-box">
                  <b>8 & 10. Nguồn gốc Dataset (9,865 ảnh, 6 class):</b> Thuộc bộ <i>Online Proctoring System Dataset</i>{' '}
                  (công bố bởi nhóm nghiên cứu giám sát thi tự động trên Roboflow Universe / Kaggle), trích xuất từ webcam
                  người học thực tế với 6 hành vi gốc và gán nhãn lại về 2 lớp <code>phone (1)</code> / <code>no_phone (0)</code>.
                </div>
                <div className="cm-box">
                  <b>7. Mô hình 1 & Mô hình 2 sử dụng thuật toán gì?</b>
                  <br />• <b>Mô hình 1 (KNN Classifier):</b> Thuật toán <i>K-Láng giềng gần nhất</i> tính khoảng cách
                  Euclidean có trọng số nghịch đảo khoảng cách trên vector chuẩn hóa Z-score 2,164 chiều.
                  <br />• <b>Mô hình 2 (SVM Classifier):</b> Thuật toán <i>Support Vector Machine (C-SVC)</i> tối ưu siêu
                  phẳng biên cực đại kết hợp nhân phi tuyến <b>RBF Kernel</b> và Platt Scaling.
                  <br />• <b>Mô hình 3 & 4:</b> <i>Logistic Regression (Sigmoid + L2)</i> và <i>Random Forest (Bagging 250 cây CART)</i>.
                </div>
                <div className="cm-box">
                  <b>9. Đánh giá mô hình tốt hơn dựa trên 2 tiêu chí:</b>
                  <br />• <b>Tiêu chí 1 (85%):</b> Chất lượng phát hiện vi phạm (<b>F1-score & Recall</b> lớp{' '}
                  <code>phone=1</code>) để không bỏ sót hành vi gian lận/mất tập trung và giảm cảnh báo giả.
                  <br />• <b>Tiêu chí 2 (15%):</b> Hiệu năng suy luận thời gian thực (<b>ms/ảnh</b> thấp, ổn định qua
                  5-Fold Stratified CV để chạy mượt trên API & Webcam).
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
