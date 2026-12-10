import { useEffect, useState } from 'react'
import {
  checkBackendHealth,
  deleteSpamPrediction,
  fetchModelInfo,
  fetchSamples,
  fetchSpamHistory,
  fetchSpamStats,
  predictBatchCsv,
  predictEmail,
  reloadPythonModel,
} from './api'
import type {
  AlgorithmComparisonReport,
  BatchPredictionResponse,
  EmailPredictionResult,
  ModelInfoResponse,
  PresetEmailItem,
  SpamPredictionDto,
  SpamPredictionStats,
} from './api'

type MenuId = 'predict' | 'batch' | 'history' | 'dashboard' | 'settings'

const MENU_ITEMS: { id: MenuId; icon: string; label: string }[] = [
  { id: 'predict', icon: '✉️', label: 'Phân loại Email' },
  { id: 'batch', icon: '📄', label: 'Phân loại Hàng loạt CSV' },
  { id: 'history', icon: '📋', label: 'Nhật ký Phân loại' },
  { id: 'dashboard', icon: '📊', label: 'Thống kê & 3 Mô hình' },
  { id: 'settings', icon: '⚙️', label: 'Hệ thống & Swagger' },
]

const PAGE_HEADERS: Record<MenuId, { title: string; description: string }> = {
  predict: {
    title: 'Phân loại nội dung Email Spam / Ham',
    description:
      'Nhập tiêu đề và nội dung email (hoặc chọn mẫu thử) để tiền xử lý văn bản, trích xuất đặc trưng TF-IDF và đối chiếu đồng thời 3 thuật toán: Naive Bayes, SVM và Logistic Regression.',
  },
  batch: {
    title: 'Phân loại Email hàng loạt từ tệp CSV',
    description:
      'Tải lên file CSV chứa danh sách email (hỗ trợ trực tiếp định dạng spam_email.csv) để quét thư rác hàng loạt và xuất báo cáo CSV.',
  },
  history: {
    title: 'Nhật ký phân loại Email Spam / Ham',
    description:
      'Tra cứu, lọc theo nhãn Spam / Ham, xuất CSV và quản lý lịch sử dự đoán lưu trữ qua ASP.NET Core 10 API & SQL Server.',
  },
  dashboard: {
    title: 'Thống kê & Đối sánh 3 Mô hình Phân loại',
    description:
      'Theo dõi từ điển TF-IDF, tỷ lệ thư rác, bảng đánh giá Accuracy, Precision, Recall, F1-score, ROC-AUC và Confusion Matrix của Naive Bayes, SVM, Logistic Regression.',
  },
  settings: {
    title: 'Trạng thái hệ thống & Tài liệu Swagger',
    description:
      'Kiểm tra kết nối giữa React Frontend (5173), Python Flask AI (5000), .NET 10 SpamGuard.Api (5049) và mở nhanh Swagger UI kép.',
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

function SpamBadge({ label, cls }: { label?: string; cls?: number }) {
  const isSpam = cls === 1 || label === 'spam'
  return isSpam ? (
    <span className="badge-spam">SPAM (1) — Thư rác</span>
  ) : (
    <span className="badge-ham">HAM (0) — Hợp lệ</span>
  )
}

function ConfusionMatrixSection({ report }: { report?: AlgorithmComparisonReport | null }) {
  if (!report || !report.confusion_matrices || Object.keys(report.confusion_matrices).length === 0) {
    return (
      <div style={{ fontSize: 13, color: '#6b657b' }}>
        Chưa có dữ liệu Confusion Matrix. Hãy đặt <code>spam_email.csv</code> vào <code>data/raw/</code>, chạy các
        Notebook <code>00..04</code> (hoặc <code>python train_spam_model.py</code>) rồi bấm <b>Nạp lại mô hình (.pkl)</b>.
      </div>
    )
  }

  return (
    <div className="cm-grid">
      {Object.entries(report.confusion_matrices).map(([algo, cm]) => {
        const tn = cm?.[0]?.[0] ?? 0
        const fp = cm?.[0]?.[1] ?? 0
        const fn = cm?.[1]?.[0] ?? 0
        const tp = cm?.[1]?.[1] ?? 0
        const isWin = report.winner === algo
        return (
          <div key={algo} className="cm-box" style={{ borderColor: isWin ? '#10b981' : '#e4e0ec' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
              <strong style={{ fontSize: 13 }}>{algo}</strong>
              {isWin && <span className="badge-ham">Winner</span>}
            </div>
            <table className="data-table" style={{ fontSize: 11.5 }}>
              <thead>
                <tr>
                  <th>Thực \ Đoán</th>
                  <th>Ham (0)</th>
                  <th>Spam (1)</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><b>Ham (0)</b></td>
                  <td style={{ background: '#ecfdf5', fontWeight: 700 }}>TN = {tn}</td>
                  <td style={{ background: '#fff1f2' }}>FP = {fp}</td>
                </tr>
                <tr>
                  <td><b>Spam (1)</b></td>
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
  const [activeMenu, setActiveMenu] = useState<MenuId>('predict')
  const [presets, setPresets] = useState<PresetEmailItem[]>([])
  const [modelInfo, setModelInfo] = useState<ModelInfoResponse | null>(null)
  const [backendOnline, setBackendOnline] = useState<boolean>(false)
  const [feedback, setFeedback] = useState<{ type: 'info' | 'ok' | 'err'; text: string } | null>(null)

  // Single email form
  const [sender, setSender] = useState<string>('promo@lucky-prize-winner.biz')
  const [subject, setSubject] = useState<string>('URGENT! Congratulations you WON $5,000 FREE cash!')
  const [body, setBody] = useState<string>(
    'Click http://claim-free-cash-now.biz immediately to verify your account and claim your guaranteed $5,000 lottery reward!',
  )
  const [note, setNote] = useState<string>('')
  const [loadingPredict, setLoadingPredict] = useState<boolean>(false)
  const [result, setResult] = useState<EmailPredictionResult | null>(null)

  // Batch CSV
  const [csvFile, setCsvFile] = useState<File | null>(null)
  const [loadingBatch, setLoadingBatch] = useState<boolean>(false)
  const [batchResult, setBatchResult] = useState<BatchPredictionResponse | null>(null)

  // History & stats
  const [historyItems, setHistoryItems] = useState<SpamPredictionDto[]>([])
  const [historyFromBackend, setHistoryFromBackend] = useState<boolean>(true)
  const [searchTerm, setSearchTerm] = useState<string>('')
  const [filterLabel, setFilterLabel] = useState<string>('')
  const [stats, setStats] = useState<SpamPredictionStats | null>(null)

  async function refreshStatus() {
    try {
      const [sRes, mRes, bOk] = await Promise.all([
        fetchSamples(),
        fetchModelInfo(),
        checkBackendHealth(),
      ])
      setPresets(sRes.presets || [])
      setModelInfo(mRes)
      setBackendOnline(bOk)
    } catch (err) {
      setFeedback({
        type: 'err',
        text: err instanceof Error ? err.message : 'Chưa kết nối được dịch vụ Python AI (cổng 5000).',
      })
    }
  }

  async function loadHistory() {
    try {
      const [h, st] = await Promise.all([
        fetchSpamHistory(searchTerm || undefined, filterLabel || undefined),
        fetchSpamStats(),
      ])
      setHistoryItems(h.items)
      setHistoryFromBackend(h.fromBackend)
      setStats(st)
    } catch {
      // Ignore initial transient errors
    }
  }

  useEffect(() => {
    void refreshStatus()
    void loadHistory()
  }, [])

  async function handlePredict(saveToDb: boolean) {
    if (!subject.trim() && !body.trim()) {
      setFeedback({ type: 'err', text: 'Vui lòng nhập tiêu đề hoặc nội dung email để phân loại.' })
      return
    }
    setLoadingPredict(true)
    setFeedback(null)
    try {
      const res = await predictEmail({ sender, subject, body, note }, saveToDb)
      setResult(res)
      if (saveToDb) {
        await loadHistory()
        setFeedback({
          type: 'ok',
          text: res.database_saved
            ? 'Đã phân loại email và lưu bản ghi vào SQL Server (.NET 10 API).'
            : `Đã phân loại email (${res.database_message || 'Lưu tạm trên bộ nhớ Python'}).`,
        })
      }
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi phân loại email.' })
    } finally {
      setLoadingPredict(false)
    }
  }

  async function handleBatchSubmit() {
    if (!csvFile) {
      setFeedback({ type: 'err', text: 'Hãy chọn một tệp CSV để phân loại hàng loạt.' })
      return
    }
    setLoadingBatch(true)
    setFeedback(null)
    try {
      const res = await predictBatchCsv(csvFile)
      setBatchResult(res)
      setFeedback({
        type: 'ok',
        text: `Đã phân loại ${res.total_rows} email: phát hiện ${res.summary.spam_count} Spam (${res.summary.spam_rate_pct}%).`,
      })
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi xử lý file CSV.' })
    } finally {
      setLoadingBatch(false)
    }
  }

  async function handleReloadModel() {
    setFeedback({ type: 'info', text: 'Đang nạp lại bộ TF-IDF Vectorizer & 3 mô hình .pkl...' })
    try {
      const res = await reloadPythonModel()
      await refreshStatus()
      setFeedback({ type: res.model_ready ? 'ok' : 'info', text: res.message })
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi nạp lại mô hình.' })
    }
  }

  function exportBatchCsv() {
    if (!batchResult) return
    const header = ['Dong', 'NhanThucTe', 'NhanDuDoan', 'XacSuatSpam', 'DoTinCay', 'MucRuiRo', 'MoHinh', 'NoiDungRutGon']
    const rows = batchResult.items.map((x) => [
      x.row_index,
      x.actual_label || '',
      x.predicted_label,
      x.spam_probability,
      x.confidence_score,
      `"${x.risk_label.replace(/"/g, '""')}"`,
      x.algorithm,
      `"${x.text_preview.replace(/"/g, '""')}"`,
    ])
    const csv = '\uFEFF' + [header.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `spamguard_batch_${Date.now()}.csv`
    a.click()
  }

  const report = modelInfo?.algorithm_comparison
  const headerInfo = PAGE_HEADERS[activeMenu]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">ESH</div>
          <div>
            <div className="brand-name">EmailSH</div>
            <div className="brand-subtitle">Hệ thống phân loại Email Spam/Ham</div>
          </div>
        </div>

        <div className="sidebar-section-title">DANH MỤC CHỨC NĂNG</div>
        <nav className="sidebar-menu">
          {MENU_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`menu-item ${activeMenu === item.id ? 'active' : ''}`}
              onClick={() => {
                if (item.id === 'history' || item.id === 'dashboard') void loadHistory()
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
            <b>Hệ thống Phân Loại Email Spam và Ham bằng Mô Hình Học Máy</b>.
          </div>
          <div className="sidebar-version">EmailSH • Design by Dagkoii</div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <div className="breadcrumb">SpamGuard ML / {MENU_ITEMS.find((m) => m.id === activeMenu)?.label}</div>
            <h1>{headerInfo.title}</h1>
            <p className="page-description">{headerInfo.description}</p>
          </div>

          <div className="topbar-actions">
            <span className={`status-pill ${modelInfo?.model_ready ? 'ok' : 'warn'}`}>
              <span className="dot" />
              {modelInfo?.model_ready ? `Trained ML (${modelInfo.winner})` : 'Demo Baseline (Chờ spam_email.csv)'}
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
              borderColor: feedback.type === 'err' ? '#fecaca' : feedback.type === 'ok' ? '#bbf7d0' : '#ddd6fe',
              background: feedback.type === 'err' ? '#fef2f2' : feedback.type === 'ok' ? '#f0fdf4' : '#f5f3ff',
              color: feedback.type === 'err' ? '#991b1b' : feedback.type === 'ok' ? '#166534' : '#5b21b6',
            }}
          >
            {feedback.text}
          </div>
        )}

        {/* TAB 1: PREDICT SINGLE EMAIL */}
        {activeMenu === 'predict' && (
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.05fr) minmax(0, 1.25fr)', gap: 18 }}>
            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>Nhập nội dung Email cần kiểm tra</h3>

              <div style={{ marginBottom: 10 }}>
                <label style={{ fontSize: 11.5, fontWeight: 600 }}> Chọn nhanh mẫu Email tham chiếu</label>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: 6, marginTop: 6 }}>
                  {presets.map((p) => (
                    <button
                      key={p.id}
                      type="button"
                      className="secondary-button"
                      style={{ justifyContent: 'flex-start', textAlign: 'left', fontSize: 11.5, padding: '6px 10px' }}
                      onClick={() => {
                        setSender(p.email.sender || '')
                        setSubject(p.email.subject || '')
                        setBody(p.email.body)
                        setNote(p.email.note || '')
                      }}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 10 }}>
                <div>
                  <label style={{ fontSize: 11.5, fontWeight: 600 }}>Người gửi (Sender)</label>
                  <input
                    className="input-field"
                    value={sender}
                    onChange={(e) => setSender(e.target.value)}
                    placeholder="vd: sender@example.com"
                  />
                </div>
                <div>
                  <label style={{ fontSize: 11.5, fontWeight: 600 }}>Ghi chú</label>
                  <input
                    className="input-field"
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="Ghi chú tùy chọn..."
                  />
                </div>
              </div>

              <div style={{ marginBottom: 10 }}>
                <label style={{ fontSize: 11.5, fontWeight: 600 }}>Tiêu đề Email (Subject)</label>
                <input
                  className="input-field"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Nhập tiêu đề email..."
                />
              </div>

              <div style={{ marginBottom: 14 }}>
                <label style={{ fontSize: 11.5, fontWeight: 600 }}>Nội dung Email (Body)</label>
                <textarea
                  rows={6}
                  className="input-field"
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  placeholder="Dán nội dung email cần kiểm tra Spam / Ham..."
                />
              </div>

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="primary-button"
                  disabled={loadingPredict}
                  onClick={() => void handlePredict(true)}
                >
                  {loadingPredict ? 'Đang phân tích...' : '🔍 Phân loại & Lưu lịch sử'}
                </button>
                <button
                  type="button"
                  className="secondary-button"
                  disabled={loadingPredict}
                  onClick={() => void handlePredict(false)}
                >
                  ⚡ Kiểm tra nhanh (Không lưu DB)
                </button>
              </div>
            </div>

            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>Kết quả Phân loại & Đối chiếu 3 Thuật toán</h3>
              {!result ? (
                <div style={{ color: '#787287', fontSize: 13, padding: '16px 0' }}>
                  Bấm <b>"Phân loại & Lưu lịch sử"</b> bên trái để xem kết quả dự đoán Spam / Ham, các từ khóa TF-IDF nổi
                  bật và bảng đối sánh giữa Naive Bayes, SVM và Logistic Regression.
                </div>
              ) : (
                <>
                  <div
                    style={{
                      padding: 14,
                      borderRadius: 8,
                      marginBottom: 14,
                      border: '1px solid',
                      borderColor: result.is_spam ? '#fca5a5' : '#86efac',
                      background: result.is_spam ? '#fef2f2' : '#f0fdf4',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 12,
                      flexWrap: 'wrap',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: 11.5, color: '#585268', marginBottom: 4 }}>
                        Mô hình chính: <b>{result.algorithm_label}</b> ({result.processing_ms} ms)
                      </div>
                      <div style={{ fontSize: 18, fontWeight: 800, color: result.is_spam ? '#b91c1c' : '#15803d' }}>
                        {result.is_spam ? '🚨 PHÁT HIỆN THƯ RÁC (SPAM = 1)' : '✅ EMAIL HỢP LỆ (HAM = 0)'}
                      </div>
                      <div style={{ fontSize: 12, marginTop: 3 }}>{result.risk_label}</div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <div style={{ fontSize: 11, color: '#5d576b' }}>Xác suất Spam</div>
                      <div style={{ fontSize: 22, fontWeight: 800 }}>{formatPct(result.spam_probability)}</div>
                    </div>
                  </div>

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
                    <div>
                      <b>Văn bản sau tiền xử lý:</b> <code>{result.clean_text_preview}</code>
                    </div>
                    <div style={{ marginTop: 6 }}>
                      <b>Tín hiệu cấu trúc:</b> {result.signals.word_count} từ • {result.signals.url_count} URL •{' '}
                      {result.signals.exclamation_count} dấu <code>!</code> • Chữ in hoa:{' '}
                      {formatPct(result.signals.uppercase_ratio)}
                    </div>
                    {result.top_tfidf_terms.length > 0 && (
                      <div style={{ marginTop: 6 }}>
                        <b>Đặc trưng TF-IDF trọng số cao:</b>{' '}
                        {result.top_tfidf_terms.map((t) => `${t.term} (${t.tfidf_weight})`).join(', ')}
                      </div>
                    )}
                  </div>

                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Thuật toán</th>
                        <th>Kết quả</th>
                        <th>Xác suất Spam</th>
                        <th>Độ tin cậy</th>
                        <th>F1 Holdout</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.comparisons.map((c) => (
                        <tr key={c.algorithm_key} className={c.is_primary ? 'winner-row' : ''}>
                          <td>
                            <b>{c.algorithm_label}</b> {c.is_primary && '⭐'}
                          </td>
                          <td>
                            <SpamBadge label={c.predicted_label} cls={c.predicted_class} />
                          </td>
                          <td>{formatPct(c.spam_probability)}</td>
                          <td>{formatPct(c.confidence_score)}</td>
                          <td>{c.f1_score != null ? formatPct(c.f1_score) : 'Chờ train'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
            </div>
          </div>
        )}

        {/* TAB 2: BATCH CSV */}
        {activeMenu === 'batch' && (
          <div className="panel">
            <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap', marginBottom: 16 }}>
              <input
                type="file"
                accept=".csv"
                className="input-field"
                style={{ maxWidth: 360 }}
                onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
              />
              <button
                type="button"
                className="primary-button"
                disabled={loadingBatch}
                onClick={() => void handleBatchSubmit()}
              >
                {loadingBatch ? 'Đang quét CSV...' : '🚀 Phân loại hàng loạt'}
              </button>
              {batchResult && (
                <button type="button" className="secondary-button" onClick={exportBatchCsv}>
                  📥 Xuất Báo cáo CSV
                </button>
              )}
            </div>

            {batchResult && (
              <>
                <div className="stats-grid">
                  <div className="stat-card">
                    <div className="stat-title">Tổng Email đã quét</div>
                    <div className="stat-value">{batchResult.total_rows}</div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-title">Phát hiện Spam (1)</div>
                    <div className="stat-value" style={{ color: '#dc2626' }}>
                      {batchResult.summary.spam_count}
                    </div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-title">Email Hợp lệ Ham (0)</div>
                    <div className="stat-value" style={{ color: '#059669' }}>
                      {batchResult.summary.ham_count}
                    </div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-title">Tỷ lệ Thư rác</div>
                    <div className="stat-value">{batchResult.summary.spam_rate_pct}%</div>
                  </div>
                </div>

                <table className="data-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Nội dung Email rút gọn</th>
                      <th>Nhãn gốc</th>
                      <th>Dự đoán</th>
                      <th>Xác suất Spam</th>
                      <th>Thuật toán</th>
                    </tr>
                  </thead>
                  <tbody>
                    {batchResult.items.slice(0, 100).map((row) => (
                      <tr key={row.row_index}>
                        <td>{row.row_index}</td>
                        <td style={{ maxWidth: 420 }}>{row.text_preview}</td>
                        <td>{row.actual_label || '—'}</td>
                        <td>
                          <SpamBadge label={row.predicted_label} cls={row.predicted_class} />
                        </td>
                        <td>{formatPct(row.spam_probability)}</td>
                        <td>{row.algorithm}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {batchResult.items.length > 100 && (
                  <div style={{ marginTop: 10, fontSize: 12.5, color: '#585268' }}>
                    Đang hiển thị xem trước <b>100 / {batchResult.total_rows}</b> email đầu tiên trên bảng để giao diện
                    mượt. Các thẻ thống kê phía trên và nút <b>Xuất Báo cáo CSV</b> chứa đầy đủ toàn bộ{' '}
                    <b>{batchResult.total_rows}</b> dòng.
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* TAB 3: HISTORY */}
        {activeMenu === 'history' && (
          <div className="panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', marginBottom: 14 }}>
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <input
                  className="input-field"
                  style={{ width: 250 }}
                  placeholder="Tìm người gửi, tiêu đề, nội dung..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                />
                <select
                  className="input-field"
                  style={{ width: 180 }}
                  value={filterLabel}
                  onChange={(e) => setFilterLabel(e.target.value)}
                >
                  <option value="">Tất cả nhãn</option>
                  <option value="spam">🚨 Spam (Thư rác)</option>
                  <option value="ham">✅ Ham (Hợp lệ)</option>
                </select>
                <button type="button" className="primary-button" onClick={() => void loadHistory()}>
                  Lọc nhật ký
                </button>
              </div>
              <span className="status-pill">
                Nguồn: {historyFromBackend ? '.NET 10 (SQL Server / JSON Fallback)' : 'Python RAM History'}
              </span>
            </div>

            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Người gửi / Tiêu đề</th>
                  <th>Trích đoạn nội dung</th>
                  <th>Kết quả</th>
                  <th>Xác suất Spam</th>
                  <th>Mô hình</th>
                  <th>Thời gian</th>
                  <th>Xóa</th>
                </tr>
              </thead>
              <tbody>
                {historyItems.length === 0 ? (
                  <tr>
                    <td colSpan={8} style={{ textAlign: 'center', color: '#787287', padding: 20 }}>
                      Chưa có lượt phân loại nào được lưu.
                    </td>
                  </tr>
                ) : (
                  historyItems.map((item) => (
                    <tr key={item.predictionId}>
                      <td>#{item.predictionId}</td>
                      <td>
                        <div><b>{item.subject || '(Không tiêu đề)'}</b></div>
                        <div style={{ fontSize: 11, color: '#787287' }}>{item.sender || 'Ẩn danh'}</div>
                      </td>
                      <td style={{ maxWidth: 320 }}>{item.bodyPreview}</td>
                      <td>
                        <SpamBadge label={item.predictedLabel} cls={item.predictedClass} />
                      </td>
                      <td>{formatPct(item.spamProbability)}</td>
                      <td>{item.algorithm}</td>
                      <td>{formatDateTime(item.predictedAt)}</td>
                      <td>
                        {historyFromBackend && (
                          <button
                            type="button"
                            className="secondary-button"
                            style={{ padding: '4px 8px', minHeight: 28, fontSize: 11 }}
                            onClick={async () => {
                              await deleteSpamPrediction(item.predictionId)
                              await loadHistory()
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

        {/* TAB 4: DASHBOARD & 3 MODELS */}
        {activeMenu === 'dashboard' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-title">Từ điển TF-IDF</div>
                <div className="stat-value">{report?.vocab_size ?? 'Chờ train'}</div>
                <div className="stat-sub">Unigram + Bigram (models/.../tfidf_vectorizer)</div>
              </div>
              <div className="stat-card">
                <div className="stat-title">Tổng mẫu Dataset</div>
                <div className="stat-value">{report?.total_samples ?? 0}</div>
                <div className="stat-sub">
                  Spam: {report?.spam_samples ?? 0} • Ham: {report?.ham_samples ?? 0}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-title">Mô hình tốt nhất</div>
                <div className="stat-value">{report?.winner || modelInfo?.winner || 'SVM'}</div>
                <div className="stat-sub">Xếp hạng theo F1-score trên tập Test 20%</div>
              </div>
              <div className="stat-card">
                <div className="stat-title">Tổng lượt Kiểm tra</div>
                <div className="stat-value">{stats?.totalPredictions ?? historyItems.length}</div>
                <div className="stat-sub">Tỷ lệ Spam: {stats ? `${stats.spamRatePct}%` : '—'}</div>
              </div>
            </div>

            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>
                Bảng Đối sánh 3 Thuật toán Phân loại Email (Naive Bayes • SVM • Logistic Regression)
              </h3>
              {!report || !report.holdout_metrics || Object.keys(report.holdout_metrics).length === 0 ? (
                <div style={{ fontSize: 13, color: '#5c556d', lineHeight: 1.6 }}>
                  {modelInfo?.note}
                </div>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Thuật toán</th>
                      <th>Accuracy</th>
                      <th>Precision</th>
                      <th>Recall</th>
                      <th>F1-score</th>
                      <th>ROC-AUC</th>
                      <th>5-Fold CV F1</th>
                      <th>Tốc độ (ms/email)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(report.holdout_metrics).map(([algo, m]) => {
                      const cv = report.cross_validation?.summary?.[algo]
                      const isWin = report.winner === algo
                      return (
                        <tr key={algo} className={isWin ? 'winner-row' : ''}>
                          <td><b>{algo}</b> {isWin && '🏆'}</td>
                          <td>{formatPct(m.accuracy)}</td>
                          <td>{formatPct(m.precision)}</td>
                          <td>{formatPct(m.recall)}</td>
                          <td><b>{formatPct(m.f1_score)}</b></td>
                          <td>{formatPct(m.roc_auc)}</td>
                          <td>{cv ? `${formatPct(cv.f1_mean)} ± ${(cv.f1_std * 100).toFixed(1)}%` : '—'}</td>
                          <td>{m.ms_per_sample} ms</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              )}
            </div>

            <div className="panel">
              <h3 style={{ margin: '0 0 12px', fontSize: 15 }}>Confusion Matrix của 3 Mô hình</h3>
              <ConfusionMatrixSection report={report} />
            </div>
          </div>
        )}

        {/* TAB 5: SETTINGS & SWAGGER */}
        {activeMenu === 'settings' && (
          <div className="panel">
            <h3 style={{ margin: '0 0 10px', fontSize: 15 }}>Cổng API & Tài liệu Swagger UI Kép</h3>
            <p style={{ fontSize: 13, color: '#5f5970', lineHeight: 1.6 }}>
              Hệ thống EmailSH / SpamGuard ML được thiết kế theo kiến trúc 3 tầng giống nhánh <code>Khoi</code>. File
              Postman kiểm thử sẵn sàng tại <code>postman/SpamGuard_ML.postman_collection.json</code>.
            </p>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 14 }}>
              <a
                href={`${window.location.protocol}//${window.location.hostname}:5000/swagger`}
                target="_blank"
                rel="noreferrer"
                className="primary-button"
              >
                🐍 Mở Python AI Swagger (5000)
              </a>
              <a
                href={`${window.location.protocol}//${window.location.hostname}:5049/swagger`}
                target="_blank"
                rel="noreferrer"
                className="secondary-button"
              >
                🟣 Mở .NET 10 Swagger Kép (5049)
              </a>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
