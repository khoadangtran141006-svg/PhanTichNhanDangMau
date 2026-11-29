import { useEffect, useState } from 'react'
import {
  deletePricePrediction,
  fetchMemoryPredictions,
  fetchModelInfo,
  fetchPricePredictions,
  fetchPriceStats,
  fetchSpecOptions,
  predictAndSavePrice,
  predictBatchCsv,
  predictPreview,
  reloadPythonModel,
} from './api'
import type {
  AlgorithmComparisonReport,
  BatchPredictionResponse,
  ModelInfoResponse,
  PhoneSpecInput,
  PresetPhone,
  PredictionApiResult,
  PricePredictionDto,
  PricePredictionStats,
} from './api'

type MenuId = 'predict' | 'batch' | 'history' | 'dashboard' | 'settings'

const menuItems: { id: MenuId; icon: string; label: string }[] = [
  { id: 'predict', icon: '\uD83D\uDCF1', label: 'Dự đoán cấu hình' },
  { id: 'batch', icon: '\uD83D\uDCC4', label: 'Dự đoán hàng loạt CSV' },
  { id: 'history', icon: '\uD83D\uDCCB', label: 'Nhật ký dự đoán' },
  { id: 'dashboard', icon: '\uD83D\uDCCA', label: 'Thống kê & Mô hình' },
  { id: 'settings', icon: '\u2699', label: 'Hệ thống & Swagger' },
]

const pageDetails: Record<MenuId, { title: string; description: string }> = {
  predict: {
    title: 'Dự đoán giá bán điện thoại theo cấu hình',
    description:
      'Nhập thông số phần cứng hoặc chọn mẫu máy tham chiếu để ước tính giá khởi điểm (USD & VNĐ), phân khúc và đối chiếu kết quả giữa 4 thuật toán hồi quy.',
  },
  batch: {
    title: 'Dự đoán giá hàng loạt từ tệp CSV',
    description:
      'Tải lên file CSV chứa danh sách cấu hình điện thoại (hỗ trợ trực tiếp định dạng Kaggle Mobiles Dataset 2025) để dự đoán và xuất báo cáo CSV.',
  },
  history: {
    title: 'Nhật ký dự đoán giá điện thoại',
    description:
      'Tra cứu, lọc theo phân khúc, xuất báo cáo CSV và quản lý các lượt dự đoán đã lưu trong SQL Server thông qua ASP.NET Core 10 API.',
  },
  dashboard: {
    title: 'Thống kê & Đối sánh mô hình Hồi quy',
    description:
      'Theo dõi tổng lượt dự đoán, phân bố phân khúc giá và bảng đánh giá R², RMSE, MAE, MAPE giữa Random Forest, Gradient Boosting, Ridge và Linear Regression.',
  },
  settings: {
    title: 'Trạng thái hệ thống & Tài liệu Swagger',
    description:
      'Kiểm tra kết nối giữa React Frontend, Python Flask AI (cổng 5000), .NET 10 Web API (cổng 5049) và SQL Server; mở nhanh Swagger UI kép.',
  },
}

const DEFAULT_BRANDS = [
  'Apple',
  'Samsung',
  'Xiaomi',
  'Oppo',
  'Vivo',
  'Realme',
  'OnePlus',
  'Google',
  'Honor',
  'Huawei',
  'Motorola',
  'Sony',
  'Asus',
  'Nokia',
  'Infinix',
  'Tecno',
]

const DEFAULT_PROCESSORS = [
  'Apple Bionic',
  'Snapdragon',
  'Dimensity',
  'Helio',
  'Exynos',
  'Google Tensor',
  'Kirin',
  'Unisoc',
  'Other',
]

const DEFAULT_PRESETS: PresetPhone[] = [
  {
    id: 'galaxy-s24-ultra',
    label: 'Galaxy S24 Ultra (256GB)',
    spec: {
      brand: 'Samsung',
      model_name: 'Galaxy S24 Ultra 256GB',
      processor_brand: 'Snapdragon',
      ram_gb: 12,
      storage_gb: 256,
      battery_mah: 5000,
      screen_inches: 6.8,
      back_cam_mp: 200,
      front_cam_mp: 12,
      weight_g: 232,
      launched_year: 2024,
      note: 'Mẫu tham chiếu Flagship Android',
    },
  },
  {
    id: 'iphone-16-pro-max',
    label: 'iPhone 16 Pro Max (256GB)',
    spec: {
      brand: 'Apple',
      model_name: 'iPhone 16 Pro Max 256GB',
      processor_brand: 'Apple Bionic',
      ram_gb: 8,
      storage_gb: 256,
      battery_mah: 4685,
      screen_inches: 6.9,
      back_cam_mp: 48,
      front_cam_mp: 12,
      weight_g: 227,
      launched_year: 2024,
      note: 'Mẫu tham chiếu Flagship iOS',
    },
  },
  {
    id: 'xiaomi-14t-pro',
    label: 'Xiaomi 14T Pro (512GB)',
    spec: {
      brand: 'Xiaomi',
      model_name: 'Xiaomi 14T Pro 512GB',
      processor_brand: 'Dimensity',
      ram_gb: 12,
      storage_gb: 512,
      battery_mah: 5000,
      screen_inches: 6.67,
      back_cam_mp: 50,
      front_cam_mp: 32,
      weight_g: 209,
      launched_year: 2024,
      note: 'Mẫu tham chiếu Cận cao cấp',
    },
  },
  {
    id: 'galaxy-a15',
    label: 'Galaxy A15 (128GB)',
    spec: {
      brand: 'Samsung',
      model_name: 'Galaxy A15 128GB',
      processor_brand: 'Helio',
      ram_gb: 6,
      storage_gb: 128,
      battery_mah: 5000,
      screen_inches: 6.5,
      back_cam_mp: 50,
      front_cam_mp: 13,
      weight_g: 200,
      launched_year: 2024,
      note: 'Mẫu tham chiếu Giá rẻ',
    },
  },
]

const SEGMENT_META: Record<string, { label: string; color: string }> = {
  Budget: { label: 'Giá rẻ (< $250)', color: '#10b981' },
  MidRange: { label: 'Tầm trung ($250 – $500)', color: '#3b82f6' },
  UpperMid: { label: 'Cận cao cấp ($500 – $800)', color: '#f59e0b' },
  Flagship: { label: 'Flagship (> $800)', color: '#7c3aed' },
}

function formatUsd(val?: number | null): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return '—'
  return '$' + val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function formatVnd(val?: number | null): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return '—'
  return val.toLocaleString('vi-VN') + ' ₫'
}

function formatDateTime(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('vi-VN')
}

function SegmentBadge({ code, label }: { code?: string; label?: string }) {
  const safeCode = code && SEGMENT_META[code] ? code : 'MidRange'
  const text = label || SEGMENT_META[safeCode]?.label || safeCode
  return <span className={`segment-pill seg-${safeCode}`}>{text}</span>
}

function RegressionComparisonTable({ report }: { report?: AlgorithmComparisonReport | null }) {
  if (!report || !report.holdout_metrics) {
    return (
      <div className="feedback feedback-info" style={{ margin: 0 }}>
        <strong>Chưa có báo cáo huấn luyện trên tập dữ liệu thật.</strong> Hệ thống hiện sẵn sàng ở chế độ{' '}
        <code>Demo Baseline</code> để bạn kiểm thử toàn bộ giao diện và Swagger API trước. Khi tải{' '}
        <code>Mobiles Dataset (2025).csv</code> vào <code>data/raw/</code> và chạy Jupyter Notebook (hoặc{' '}
        <code>python train_price_model.py</code>), bảng chỉ số R², RMSE, MAE, MAPE thực tế sẽ hiển thị tại đây.
      </div>
    )
  }

  const nameMap: Record<string, string> = {
    RandomForestRegressor: 'Random Forest Regressor',
    GradientBoostingRegressor: 'Gradient Boosting Regressor',
    RidgeRegression: 'Ridge Regression (L2)',
    LinearRegression: 'Linear Regression (OLS)',
  }

  const entries = Object.entries(report.holdout_metrics).sort((a, b) => b[1].r2 - a[1].r2)

  return (
    <div>
      <div style={{ fontSize: 12, color: '#6b637b', marginBottom: 10 }}>
        Tập dữ liệu: <strong>{report.dataset_file}</strong> ({report.total_samples} mẫu · Train:{' '}
        {report.train_samples} · Test: {report.test_samples}) · Mô hình tốt nhất:{' '}
        <strong style={{ color: '#5b428f' }}>{nameMap[report.winner] ?? report.winner}</strong>
      </div>
      <div className="table-wrapper" style={{ border: '1px solid #e6e0f0', borderRadius: 8 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Thuật toán Hồi quy</th>
              <th>R² (Test)</th>
              <th>RMSE (USD)</th>
              <th>MAE (USD)</th>
              <th>MAPE (%)</th>
              <th>5-Fold CV R²</th>
              <th>Tốc độ (ms/mẫu)</th>
            </tr>
          </thead>
          <tbody>
            {entries.map(([key, m]) => {
              const cv = report.cross_validation?.summary?.[key]
              const isWinner = key === report.winner
              return (
                <tr key={key} style={isWinner ? { background: '#faf6ff', fontWeight: 600 } : undefined}>
                  <td style={{ color: '#2f2740', fontWeight: 600 }}>
                    {nameMap[key] ?? key} {isWinner && <span style={{ color: '#6d28d9' }}>★ Tốt nhất</span>}
                  </td>
                  <td>{(m.r2 * 100).toFixed(2)}%</td>
                  <td>${m.rmse.toFixed(2)}</td>
                  <td>${m.mae.toFixed(2)}</td>
                  <td>{m.mape_pct.toFixed(2)}%</td>
                  <td>
                    {cv ? `${(cv.r2_mean * 100).toFixed(2)}% ± ${(cv.r2_std * 100).toFixed(2)}%` : '—'}
                  </td>
                  <td>{typeof m.ms_per_sample === 'number' ? m.ms_per_sample.toFixed(3) : '—'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default function App() {
  const [activeMenu, setActiveMenu] = useState<MenuId>('predict')

  // Service & options state
  const [brands, setBrands] = useState<string[]>(DEFAULT_BRANDS)
  const [processors, setProcessors] = useState<string[]>(DEFAULT_PROCESSORS)
  const [presets, setPresets] = useState<PresetPhone[]>(DEFAULT_PRESETS)
  const [activePresetId, setActivePresetId] = useState<string>('galaxy-s24-ultra')

  const [pythonOnline, setPythonOnline] = useState<boolean>(false)
  const [dotnetConnected, setDotnetConnected] = useState<boolean>(false)
  const [modelInfo, setModelInfo] = useState<ModelInfoResponse | null>(null)
  const [statusBanner, setStatusBanner] = useState<string | null>(null)
  const [reloadMsg, setReloadMsg] = useState<string | null>(null)

  // Form state
  const [spec, setSpec] = useState<PhoneSpecInput>(DEFAULT_PRESETS[0].spec)
  const [predicting, setPredicting] = useState<boolean>(false)
  const [predictError, setPredictError] = useState<string | null>(null)
  const [latestResult, setLatestResult] = useState<PredictionApiResult | null>(null)

  // History & stats state
  const [records, setRecords] = useState<PricePredictionDto[]>([])
  const [stats, setStats] = useState<PricePredictionStats | null>(null)
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false)
  const [searchTerm, setSearchTerm] = useState<string>('')
  const [segmentFilter, setSegmentFilter] = useState<string>('ALL')
  const [refreshTick, setRefreshTick] = useState<number>(0)

  // Batch CSV state
  const [csvFile, setCsvFile] = useState<File | null>(null)
  const [isDragOver, setIsDragOver] = useState<boolean>(false)
  const [batchLoading, setBatchLoading] = useState<boolean>(false)
  const [batchError, setBatchError] = useState<string | null>(null)
  const [batchResult, setBatchResult] = useState<BatchPredictionResponse | null>(null)

  // Load Python AI options + model info
  useEffect(() => {
    let cancelled = false
    async function initAi() {
      try {
        const [opt, info] = await Promise.all([fetchSpecOptions(), fetchModelInfo()])
        if (cancelled) return
        setPythonOnline(true)
        if (opt.brands?.length) setBrands(opt.brands)
        if (opt.processor_brands?.length) setProcessors(opt.processor_brands)
        if (opt.presets?.length) setPresets(opt.presets)
        setModelInfo(info)
      } catch {
        if (!cancelled) setPythonOnline(false)
      }
    }
    initAi()
    return () => {
      cancelled = true
    }
  }, [refreshTick])

  // Load history & stats from .NET Backend (fallback to Python memory list if SQL Server not running)
  useEffect(() => {
    let cancelled = false
    async function loadData() {
      setLoadingHistory(true)
      try {
        const [list, st] = await Promise.all([
          fetchPricePredictions(searchTerm || undefined, segmentFilter),
          fetchPriceStats(),
        ])
        if (cancelled) return
        setRecords(list)
        setStats(st)
        setDotnetConnected(true)
        setStatusBanner(null)
      } catch (err) {
        if (cancelled) return
        setDotnetConnected(false)
        const msg = err instanceof Error ? err.message : 'Chưa kết nối được .NET Backend.'
        setStatusBanner(msg)
        try {
          const fallback = await fetchMemoryPredictions()
          if (!cancelled) setRecords(fallback)
        } catch {
          // ignore fallback error
        }
      } finally {
        if (!cancelled) setLoadingHistory(false)
      }
    }
    loadData()
    const timer = window.setInterval(loadData, 12000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [searchTerm, segmentFilter, refreshTick])

  const handleSelectPreset = (preset: PresetPhone) => {
    setActivePresetId(preset.id)
    setSpec({ ...preset.spec })
    setPredictError(null)
  }

  const updateField = <K extends keyof PhoneSpecInput>(key: K, value: PhoneSpecInput[K]) => {
    setActivePresetId('')
    setSpec((prev) => ({ ...prev, [key]: value }))
  }

  const handlePredict = async (saveToDb: boolean) => {
    setPredicting(true)
    setPredictError(null)
    try {
      const res = saveToDb ? await predictAndSavePrice(spec) : await predictPreview(spec)
      setLatestResult(res)
      setPythonOnline(true)
      if (saveToDb) {
        setRefreshTick((t) => t + 1)
      }
    } catch (err) {
      setPredictError(err instanceof Error ? err.message : 'Lỗi khi gọi dịch vụ dự đoán.')
    } finally {
      setPredicting(false)
    }
  }

  const handleDeleteRecord = async (id: number) => {
    try {
      await deletePricePrediction(id)
      setRefreshTick((t) => t + 1)
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Không thể xóa bản ghi.')
    }
  }

  const handleReloadModel = async () => {
    setReloadMsg(null)
    try {
      const res = await reloadPythonModel()
      setReloadMsg(res.message)
      setRefreshTick((t) => t + 1)
    } catch (err) {
      setReloadMsg(err instanceof Error ? err.message : 'Không thể nạp lại mô hình.')
    }
  }

  const handleDownloadSampleCsv = () => {
    const csvContent = [
      'Company Name,Model Name,Mobile Weight,RAM,Front Camera,Back Camera,Processor,Battery Capacity,Screen Size,Launched Year,Launched Price (USA)',
      'Apple,iPhone 16 Pro 256GB,199g,8GB,12MP,48MP,A18 Pro Bionic,3582mAh,6.3 inches,2024,USD 1099',
      'Samsung,Galaxy S24 Ultra 256GB,232g,12GB,12MP,200MP,Snapdragon 8 Gen 3,5000mAh,6.8 inches,2024,USD 1299',
      'Xiaomi,Xiaomi 14T Pro 512GB,209g,12GB,32MP,50MP,Dimensity 9300+,5000mAh,6.67 inches,2024,USD 799',
      'Oppo,Oppo Reno 12 256GB,177g,12GB,32MP,50MP,Dimensity 7300,5000mAh,6.7 inches,2024,USD 499',
      'Samsung,Galaxy A15 128GB,200g,6GB,13MP,50MP,Helio G99,5000mAh,6.5 inches,2024,USD 199',
    ].join('\n')
    const blob = new Blob(['\uFEFF' + csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'sample_mobiles_2025.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleRunBatch = async () => {
    if (!csvFile) return
    setBatchLoading(true)
    setBatchError(null)
    try {
      const res = await predictBatchCsv(csvFile)
      setBatchResult(res)
      setPythonOnline(true)
    } catch (err) {
      setBatchError(err instanceof Error ? err.message : 'Lỗi dự đoán file CSV.')
    } finally {
      setBatchLoading(false)
    }
  }

  const handleExportBatchCsv = () => {
    if (!batchResult?.items.length) return
    const headers = [
      'STT',
      'Hang',
      'TenMay',
      'Chip',
      'RAM_GB',
      'ROM_GB',
      'Pin_mAh',
      'ManHinh_Inch',
      'NamRaMat',
      'GiaThucTe_USD',
      'GiaDuDoan_USD',
      'GiaDuDoan_VND',
      'PhanKhuc',
      'MoHinh',
    ]
    const rows = batchResult.items.map((r) => [
      r.row_index,
      `"${r.brand}"`,
      `"${r.model_name ?? ''}"`,
      `"${r.processor_brand}"`,
      r.ram_gb,
      r.storage_gb,
      r.battery_mah,
      r.screen_inches,
      r.launched_year,
      r.actual_price_usd ?? '',
      r.predicted_price_usd,
      r.predicted_price_vnd,
      `"${r.segment_label}"`,
      `"${r.algorithm}"`,
    ])
    const csv = '\uFEFF' + [headers.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `ket_qua_du_doan_${Date.now()}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleExportHistoryCsv = () => {
    if (!records.length) return
    const headers = [
      'ID',
      'Hang',
      'TenMay',
      'Chip',
      'RAM_GB',
      'ROM_GB',
      'Pin_mAh',
      'GiaDuDoan_USD',
      'GiaDuDoan_VND',
      'PhanKhuc',
      'ThuatToan',
      'ThoiGian',
      'GhiChu',
    ]
    const rows = records.map((r) => [
      r.predictionId,
      `"${r.brand}"`,
      `"${r.modelName ?? ''}"`,
      `"${r.processorBrand}"`,
      r.ramGb,
      r.storageGb,
      r.batteryMah,
      r.predictedPriceUsd,
      r.predictedPriceVnd,
      `"${r.segmentLabel}"`,
      `"${r.algorithm}"`,
      `"${r.predictedAt}"`,
      `"${(r.note ?? '').replace(/"/g, '""')}"`,
    ])
    const csv = '\uFEFF' + [headers.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `nhat_ky_du_doan_gia_${Date.now()}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const currentPage = pageDetails[activeMenu]
  const lastSaved = records[0] ?? null
  const avgPriceUsd =
    stats?.averagePriceUsd ??
    (records.length
      ? records.reduce((s, r) => s + r.predictedPriceUsd, 0) / records.length
      : 0)

  const bestR2 = modelInfo?.metadata?.best_metrics?.r2

  return (
    <div className="app-shell">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">MP</div>
          <div className="brand-copy">
            <div className="brand-name">MobilePrice ML</div>
            <div className="brand-subtitle">Dự đoán giá điện thoại</div>
          </div>
        </div>

        <div className="sidebar-section-title">CHỨC NĂNG</div>
        <nav className="sidebar-menu" aria-label="Trình đơn chính">
          {menuItems.map((item) => (
            <button
              key={item.id}
              className={'menu-item ' + (activeMenu === item.id ? 'active' : '')}
              onClick={() => setActiveMenu(item.id)}
            >
              <span className="menu-icon" aria-hidden="true">
                {item.icon}
              </span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="data-note">
            <span className="note-mark">{dotnetConnected ? '\u2713' : '!'}</span>
            <p>
              {dotnetConnected
                ? `Đã kết nối SQL Server (${records.length} bản ghi).`
                : pythonOnline
                  ? 'Python AI sẵn sàng · Đang chờ .NET / SQL Server.'
                  : 'Đang kiểm tra kết nối tới dịch vụ AI & Backend...'}
            </p>
          </div>
          <div className="sidebar-version">Design by DangkhoiJR</div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="main-content">
        <header className="topbar">
          <div>
            <div className="breadcrumb">
              Dự đoán giá điện thoại <span>/</span> {currentPage.title}
            </div>
            <h1>{currentPage.title}</h1>
            <p className="page-description">{currentPage.description}</p>
          </div>
          <div className="topbar-actions">
            <span
              className={
                'sample-label ' +
                (pythonOnline && dotnetConnected
                  ? 'connected-label'
                  : pythonOnline
                    ? 'warning-label'
                    : '')
              }
            >
              <span />
              {pythonOnline && dotnetConnected
                ? 'SQL Server & AI sẵn sàng'
                : pythonOnline
                  ? `Python AI sẵn sàng (${modelInfo?.model_ready ? 'Đã train' : 'Demo Baseline'})`
                  : 'Chưa kết nối API'}
            </span>
            <button
              className="refresh-button"
              onClick={() => setRefreshTick((k) => k + 1)}
              disabled={loadingHistory}
            >
              Làm mới
            </button>
            <div className="profile">
              <div className="profile-avatar">SGU</div>
            </div>
          </div>
        </header>

        {statusBanner && activeMenu === 'history' && (
          <div className="feedback feedback-error" role="alert">
            {statusBanner} — Giao diện hiện hiển thị tạm thời lịch sử từ bộ nhớ Python AI Service.
          </div>
        )}

        {/* ==================== TAB 1: PREDICT ==================== */}
        {activeMenu === 'predict' && (
          <div className="gate-layout">
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h3>Thông số kỹ thuật điện thoại</h3>
                  <p>Chọn nhanh mẫu máy tham chiếu bên dưới hoặc tùy chỉnh từng thông số phần cứng.</p>
                </div>
                <span className={modelInfo?.model_ready ? 'status-pill status-open' : 'status-pill status-pending'}>
                  {modelInfo?.model_ready ? 'Mô hình ML đã huấn luyện' : 'Chế độ Demo Baseline'}
                </span>
              </div>

              {/* Presets */}
              <div className="preset-strip">
                {presets.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    className={'preset-chip ' + (activePresetId === p.id ? 'active' : '')}
                    onClick={() => handleSelectPreset(p)}
                  >
                    {p.label}
                  </button>
                ))}
              </div>

              {/* Spec Form */}
              <div className="spec-form-grid">
                <div className="form-field">
                  <label className="field-label">Hãng sản xuất (Brand)</label>
                  <select
                    className="form-input"
                    value={spec.brand}
                    onChange={(e) => updateField('brand', e.target.value)}
                  >
                    {brands.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label className="field-label">Dòng vi xử lý (Chipset)</label>
                  <select
                    className="form-input"
                    value={spec.processor_brand}
                    onChange={(e) => updateField('processor_brand', e.target.value)}
                  >
                    {processors.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label className="field-label">Năm ra mắt</label>
                  <input
                    type="number"
                    className="form-input"
                    min={2016}
                    max={2026}
                    value={spec.launched_year}
                    onChange={(e) => updateField('launched_year', Number(e.target.value))}
                  />
                </div>

                <div className="form-field form-field-wide">
                  <label className="field-label">Tên phiên bản / Model (Tùy chọn)</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="Ví dụ: Galaxy S24 Ultra 256GB..."
                    value={spec.model_name ?? ''}
                    onChange={(e) => updateField('model_name', e.target.value)}
                  />
                </div>

                <div className="form-field">
                  <label className="field-label">RAM (GB)</label>
                  <select
                    className="form-input"
                    value={spec.ram_gb}
                    onChange={(e) => updateField('ram_gb', Number(e.target.value))}
                  >
                    {[2, 3, 4, 6, 8, 12, 16, 24].map((r) => (
                      <option key={r} value={r}>
                        {r} GB
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label className="field-label">Bộ nhớ trong ROM (GB)</label>
                  <select
                    className="form-input"
                    value={spec.storage_gb}
                    onChange={(e) => updateField('storage_gb', Number(e.target.value))}
                  >
                    {[32, 64, 128, 256, 512, 1024].map((s) => (
                      <option key={s} value={s}>
                        {s >= 1024 ? '1 TB (1024 GB)' : `${s} GB`}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label className="field-label">Dung lượng Pin (mAh)</label>
                  <input
                    type="number"
                    className="form-input"
                    min={1500}
                    max={12000}
                    step={100}
                    value={spec.battery_mah}
                    onChange={(e) => updateField('battery_mah', Number(e.target.value))}
                  />
                </div>

                <div className="form-field">
                  <label className="field-label">Kích thước màn hình (inch)</label>
                  <input
                    type="number"
                    className="form-input"
                    min={4.0}
                    max={8.5}
                    step={0.1}
                    value={spec.screen_inches}
                    onChange={(e) => updateField('screen_inches', Number(e.target.value))}
                  />
                </div>

                <div className="form-field">
                  <label className="field-label">Camera sau chính (MP)</label>
                  <input
                    type="number"
                    className="form-input"
                    min={2}
                    max={250}
                    value={spec.back_cam_mp}
                    onChange={(e) => updateField('back_cam_mp', Number(e.target.value))}
                  />
                </div>

                <div className="form-field">
                  <label className="field-label">Camera trước (MP)</label>
                  <input
                    type="number"
                    className="form-input"
                    min={2}
                    max={100}
                    value={spec.front_cam_mp}
                    onChange={(e) => updateField('front_cam_mp', Number(e.target.value))}
                  />
                </div>

                <div className="form-field">
                  <label className="field-label">Trọng lượng (gram)</label>
                  <input
                    type="number"
                    className="form-input"
                    min={100}
                    max={400}
                    value={spec.weight_g}
                    onChange={(e) => updateField('weight_g', Number(e.target.value))}
                  />
                </div>

                <div className="form-field form-field-full">
                  <label className="field-label">Ghi chú lượt dự đoán (Tùy chọn)</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="Ghi chú thêm khi lưu vào SQL Server..."
                    value={spec.note ?? ''}
                    onChange={(e) => updateField('note', e.target.value)}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', padding: '0 18px 18px' }}>
                <button
                  className="primary-button"
                  disabled={predicting}
                  onClick={() => handlePredict(true)}
                >
                  {predicting ? 'Đang tính toán...' : 'Dự đoán giá & Lưu lịch sử'}
                </button>
                <button
                  className="secondary-button"
                  disabled={predicting}
                  onClick={() => handlePredict(false)}
                >
                  Dự đoán thử (Không lưu DB)
                </button>
              </div>

              {predictError && (
                <div className="feedback feedback-error" style={{ margin: '0 18px 18px' }}>
                  {predictError}
                </div>
              )}

              {/* Prediction Result */}
              {latestResult && (
                <div className="price-result-card">
                  <div className="price-result-top">
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        <strong style={{ fontSize: 16, color: '#2b223e' }}>
                          {latestResult.spec.brand}{' '}
                          {latestResult.spec.model_name || `(${latestResult.spec.ram_gb}GB / ${latestResult.spec.storage_gb}GB)`}
                        </strong>
                        <SegmentBadge
                          code={latestResult.segment_code}
                          label={latestResult.segment_label}
                        />
                      </div>
                      <div style={{ fontSize: 12, color: '#756d86', marginTop: 6 }}>
                        Mô hình chính: <strong>{latestResult.algorithm_label}</strong> &middot; Khoảng tham khảo:{' '}
                        <strong>
                          {formatUsd(latestResult.price_range_usd.min)} –{' '}
                          {formatUsd(latestResult.price_range_usd.max)}
                        </strong>
                      </div>
                      {typeof latestResult.database_saved === 'boolean' && (
                        <div
                          style={{
                            fontSize: 11.5,
                            marginTop: 4,
                            color: latestResult.database_saved ? '#1f6f46' : '#9a5b13',
                          }}
                        >
                          {latestResult.database_saved
                            ? '✓ Đã lưu bản ghi vào SQL Server (.NET Backend)'
                            : `Lưu tạm trong Python AI (${latestResult.database_message || 'SQL Server chưa bật'})`}
                        </div>
                      )}
                    </div>

                    <div className="price-badge-box">
                      <span className="price-usd">{formatUsd(latestResult.predicted_price_usd)}</span>
                      <span className="price-vnd">≈ {formatVnd(latestResult.predicted_price_vnd)}</span>
                    </div>
                  </div>

                  {/* Multi-model side-by-side comparison */}
                  <div style={{ marginTop: 14 }}>
                    <strong style={{ fontSize: 12.5, color: '#3a314c' }}>
                      Đối chiếu kết quả dự đoán trên 4 thuật toán Hồi quy:
                    </strong>
                    <div className="model-compare-grid">
                      {latestResult.comparisons.map((c) => (
                        <div
                          key={c.algorithm_key}
                          className={'model-compare-card ' + (c.is_primary ? 'primary' : '')}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <strong style={{ fontSize: 12, color: '#322946' }}>
                              {c.algorithm_label} {c.is_primary && '(Chính)'}
                            </strong>
                            <SegmentBadge code={c.segment_code} label={c.segment_label} />
                          </div>
                          <div style={{ marginTop: 8, display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                            <span style={{ fontSize: 16, fontWeight: 700, color: '#564185' }}>
                              {formatUsd(c.predicted_price_usd)}
                            </span>
                            <span style={{ fontSize: 11, color: '#7a728a' }}>
                              {formatVnd(c.predicted_price_vnd)}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </section>

            {/* Right Column */}
            <div className="right-column">
              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Lượt dự đoán gần nhất</h3>
                    <p>{dotnetConnected ? 'Đồng bộ từ SQL Server' : 'Lưu tạm trong phiên hiện tại'}</p>
                  </div>
                  <button className="text-button" onClick={() => setActiveMenu('history')}>
                    Xem tất cả <span>&rarr;</span>
                  </button>
                </div>
                <div style={{ padding: '0 18px 18px' }}>
                  {lastSaved ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                      <div
                        style={{
                          padding: '12px 14px',
                          borderRadius: 8,
                          background: '#f7f4fc',
                          border: '1px solid #e2d9f0',
                          textAlign: 'center',
                        }}
                      >
                        <div style={{ fontSize: 22, fontWeight: 800, color: '#33264f' }}>
                          {formatUsd(lastSaved.predictedPriceUsd)}
                        </div>
                        <div style={{ fontSize: 11.5, color: '#6b5994', marginTop: 3 }}>
                          ≈ {formatVnd(lastSaved.predictedPriceVnd)}
                        </div>
                      </div>
                      <div style={{ fontSize: 12, color: '#5f566e', display: 'flex', flexDirection: 'column', gap: 6 }}>
                        <div>
                          <strong>Thiết bị:</strong> {lastSaved.brand}{' '}
                          {lastSaved.modelName || `${lastSaved.ramGb}GB/${lastSaved.storageGb}GB`}
                        </div>
                        <div>
                          <strong>Cấu hình:</strong> {lastSaved.processorBrand} · RAM {lastSaved.ramGb}GB · ROM{' '}
                          {lastSaved.storageGb}GB · Pin {lastSaved.batteryMah}mAh
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <strong>Phân khúc:</strong>
                          <SegmentBadge code={lastSaved.segmentCode} label={lastSaved.segmentLabel} />
                        </div>
                        <div>
                          <strong>Thời gian:</strong> {formatDateTime(lastSaved.predictedAt)}
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="empty-state">Chưa có lượt dự đoán nào được lưu.</div>
                  )}
                </div>
              </section>

              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Luồng kiến trúc hệ thống</h3>
                    <p>Đồng bộ chuẩn Clean Architecture &amp; Microservice</p>
                  </div>
                </div>
                <div style={{ padding: '0 18px 18px', fontSize: 12, color: '#686077', lineHeight: 1.65 }}>
                  <ol style={{ paddingLeft: 18, margin: 0 }}>
                    <li>
                      <strong>React 19 + Vite</strong> gửi thông số cấu hình qua Vite Proxy tới{' '}
                      <strong>Python Flask AI (cổng 5000)</strong>.
                    </li>
                    <li>
                      <strong>Feature Engineering</strong> tạo đặc trưng tổ hợp bộ nhớ, mật độ pin, tổng MP camera và độ tuổi thiết bị.
                    </li>
                    <li>
                      <strong>4 mô hình Hồi quy</strong> (Random Forest, Gradient Boosting, Ridge, Linear) dự đoán đồng thời trên thang log-price.
                    </li>
                    <li>
                      Dịch vụ Python gửi bản ghi chuẩn hóa sang <strong>ASP.NET Core 10 API (cổng 5049)</strong> lưu vào <strong>SQL Server</strong> qua Dapper.
                    </li>
                    <li>
                      <strong>Swagger UI kép</strong> tại cổng 5049 tích hợp tài liệu của cả .NET API lẫn Python OpenAPI.
                    </li>
                  </ol>
                </div>
              </section>
            </div>
          </div>
        )}

        {/* ==================== TAB 2: BATCH CSV ==================== */}
        {activeMenu === 'batch' && (
          <section className="panel full-panel">
            <div className="panel-header panel-header-stackable">
              <div>
                <h3>Tải tệp CSV dự đoán giá hàng loạt</h3>
                <p>
                  Chấp nhận trực tiếp các cột của <code>Mobiles Dataset (2025).csv</code> trên Kaggle hoặc file CSV mẫu.
                </p>
              </div>
              <button className="secondary-button" onClick={handleDownloadSampleCsv}>
                Tải file CSV mẫu (5 máy)
              </button>
            </div>

            <div style={{ padding: '0 18px 22px' }}>
              <div
                className={`scan-dropzone ${isDragOver ? 'dragover' : ''}`}
                onDragOver={(e) => {
                  e.preventDefault()
                  setIsDragOver(true)
                }}
                onDragLeave={() => setIsDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault()
                  setIsDragOver(false)
                  if (e.dataTransfer.files?.[0]) {
                    setCsvFile(e.dataTransfer.files[0])
                    setBatchError(null)
                  }
                }}
                onClick={() => (document.getElementById('batch-csv-input') as HTMLInputElement)?.click()}
              >
                <input
                  id="batch-csv-input"
                  type="file"
                  accept=".csv,text/csv"
                  style={{ display: 'none' }}
                  onChange={(e) => {
                    if (e.target.files?.[0]) {
                      setCsvFile(e.target.files[0])
                      setBatchError(null)
                    }
                  }}
                />
                <div className="dropzone-icon">{'\uD83D\uDCC2'}</div>
                <div className="dropzone-title">
                  {csvFile ? `Đã chọn tệp: ${csvFile.name}` : 'Kéo thả file .CSV vào đây hoặc bấm để chọn tệp'}
                </div>
                <div className="dropzone-sub">
                  Tối đa 500 dòng / lần chạy · Dung lượng tối đa 5 MB
                </div>
              </div>

              {batchError && (
                <div className="feedback feedback-error" style={{ marginTop: 14 }}>
                  {batchError}
                </div>
              )}

              {csvFile && (
                <div style={{ display: 'flex', gap: 10, marginTop: 14, flexWrap: 'wrap' }}>
                  <button className="primary-button" onClick={handleRunBatch} disabled={batchLoading}>
                    {batchLoading ? 'Đang phân tích CSV...' : 'Chạy dự đoán hàng loạt'}
                  </button>
                  <button
                    className="secondary-button"
                    onClick={() => {
                      setCsvFile(null)
                      setBatchResult(null)
                    }}
                  >
                    Bỏ chọn tệp
                  </button>
                  {batchResult && (
                    <button className="secondary-button" onClick={handleExportBatchCsv}>
                      Xuất kết quả ra CSV
                    </button>
                  )}
                </div>
              )}

              {batchResult && (
                <div style={{ marginTop: 18 }}>
                  <div className="stats-grid" style={{ marginBottom: 14 }}>
                    <article className="stat-card">
                      <div className="stat-heading">
                        <span>Số thiết bị xử lý</span>
                      </div>
                      <div className="stat-number">{batchResult.total_rows}</div>
                      <div className="stat-label">{batchResult.filename}</div>
                    </article>
                    <article className="stat-card">
                      <div className="stat-heading">
                        <span>Giá thấp nhất</span>
                      </div>
                      <div className="stat-number">{formatUsd(batchResult.summary.min_price_usd)}</div>
                      <div className="stat-label">Dự đoán thấp nhất</div>
                    </article>
                    <article className="stat-card">
                      <div className="stat-heading">
                        <span>Giá trung bình</span>
                      </div>
                      <div className="stat-number">{formatUsd(batchResult.summary.avg_price_usd)}</div>
                      <div className="stat-label">Trung bình toàn danh sách</div>
                    </article>
                    <article className="stat-card">
                      <div className="stat-heading">
                        <span>Giá cao nhất</span>
                      </div>
                      <div className="stat-number">{formatUsd(batchResult.summary.max_price_usd)}</div>
                      <div className="stat-label">Dự đoán cao nhất</div>
                    </article>
                  </div>

                  <div className="table-wrapper" style={{ border: '1px solid #e6e0f0', borderRadius: 8 }}>
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>#</th>
                          <th>Hãng</th>
                          <th>Tên máy</th>
                          <th>Chipset</th>
                          <th>RAM / ROM</th>
                          <th>Pin</th>
                          <th>Giá gốc (CSV)</th>
                          <th>Giá dự đoán (USD)</th>
                          <th>Quy đổi (VNĐ)</th>
                          <th>Phân khúc</th>
                        </tr>
                      </thead>
                      <tbody>
                        {batchResult.items.map((item) => (
                          <tr key={item.row_index}>
                            <td className="scan-id">#{item.row_index}</td>
                            <td>
                              <strong>{item.brand}</strong>
                            </td>
                            <td>{item.model_name || '—'}</td>
                            <td>{item.processor_brand}</td>
                            <td>
                              {item.ram_gb}GB / {item.storage_gb}GB
                            </td>
                            <td>{item.battery_mah} mAh</td>
                            <td>{item.actual_price_usd ? formatUsd(item.actual_price_usd) : '—'}</td>
                            <td style={{ fontWeight: 700, color: '#4d397b' }}>
                              {formatUsd(item.predicted_price_usd)}
                            </td>
                            <td>{formatVnd(item.predicted_price_vnd)}</td>
                            <td>
                              <SegmentBadge code={item.segment_code} label={item.segment_label} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          </section>
        )}

        {/* ==================== TAB 3: HISTORY ==================== */}
        {activeMenu === 'history' && (
          <section className="panel full-panel">
            <div className="panel-header panel-header-stackable">
              <div>
                <h3>Danh sách các lượt dự đoán giá điện thoại</h3>
                <p>
                  Hiển thị {records.length} bản ghi{' '}
                  {dotnetConnected ? 'từ bảng PricePredictions (SQL Server).' : '(bộ nhớ tạm Python AI).'}
                </p>
              </div>
              <div style={{ display: 'flex', gap: 9, alignItems: 'center', flexWrap: 'wrap' }}>
                <select
                  className="form-input"
                  style={{ width: 'auto', minHeight: 35 }}
                  value={segmentFilter}
                  onChange={(e) => setSegmentFilter(e.target.value)}
                >
                  <option value="ALL">Tất cả phân khúc</option>
                  <option value="Budget">Giá rẻ</option>
                  <option value="MidRange">Tầm trung</option>
                  <option value="UpperMid">Cận cao cấp</option>
                  <option value="Flagship">Flagship</option>
                </select>
                <label className="search-box">
                  <span aria-hidden="true">{'\u2315'}</span>
                  <input
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    placeholder="Tìm theo hãng, model, chip..."
                  />
                </label>
                <button className="primary-button" onClick={handleExportHistoryCsv}>
                  Xuất CSV
                </button>
              </div>
            </div>

            {loadingHistory ? (
              <div className="empty-state">Đang tải nhật ký dự đoán...</div>
            ) : records.length === 0 ? (
              <div className="empty-state">Chưa có bản ghi dự đoán nào phù hợp.</div>
            ) : (
              <div className="table-wrapper">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>#ID</th>
                      <th>Thiết bị</th>
                      <th>Vi xử lý</th>
                      <th>RAM / ROM</th>
                      <th>Pin / Màn hình</th>
                      <th>Giá dự đoán (USD)</th>
                      <th>Giá quy đổi (VNĐ)</th>
                      <th>Phân khúc</th>
                      <th>Thời gian</th>
                      <th>Ghi chú</th>
                      {dotnetConnected && <th style={{ textAlign: 'center' }}>Thao tác</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((r) => (
                      <tr key={r.predictionId}>
                        <td className="scan-id">#{r.predictionId}</td>
                        <td>
                          <strong style={{ color: '#2e2640' }}>{r.brand}</strong>
                          {r.modelName ? <div style={{ fontSize: 10.5, color: '#847c93' }}>{r.modelName}</div> : null}
                        </td>
                        <td>{r.processorBrand}</td>
                        <td>
                          {r.ramGb}GB / {r.storageGb}GB
                        </td>
                        <td>
                          {r.batteryMah}mAh · {r.screenInches}"
                        </td>
                        <td style={{ fontWeight: 700, color: '#4d397b' }}>
                          {formatUsd(r.predictedPriceUsd)}
                        </td>
                        <td>{formatVnd(r.predictedPriceVnd)}</td>
                        <td>
                          <SegmentBadge code={r.segmentCode} label={r.segmentLabel} />
                        </td>
                        <td>{formatDateTime(r.predictedAt)}</td>
                        <td style={{ color: '#888094', fontSize: 11 }}>{r.note || '—'}</td>
                        {dotnetConnected && (
                          <td style={{ textAlign: 'center' }}>
                            <button
                              className="text-button"
                              style={{ color: '#dc2626' }}
                              onClick={() => handleDeleteRecord(r.predictionId)}
                            >
                              Xóa
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}

        {/* ==================== TAB 4: DASHBOARD ==================== */}
        {activeMenu === 'dashboard' && (
          <>
            <section className="stats-grid" aria-label="Chỉ số tổng quan">
              <article className="stat-card">
                <div className="stat-heading">
                  <span className="stat-icon">{'\uD83D\uDCCA'}</span>
                  <span>Toàn bộ</span>
                </div>
                <div className="stat-number">{stats?.totalPredictions ?? records.length}</div>
                <div className="stat-label">Tổng lượt dự đoán giá</div>
              </article>

              <article className="stat-card">
                <div className="stat-heading">
                  <span className="stat-icon">{'\uD83D\uDCC5'}</span>
                  <span>Hôm nay</span>
                </div>
                <div className="stat-number">{stats?.todayPredictions ?? records.length}</div>
                <div className="stat-label">Lượt dự đoán trong ngày</div>
              </article>

              <article className="stat-card">
                <div className="stat-heading">
                  <span className="stat-icon">{'\uD83D\uDCB5'}</span>
                  <span>Trung bình</span>
                </div>
                <div className="stat-number">{avgPriceUsd ? formatUsd(avgPriceUsd) : '$0.00'}</div>
                <div className="stat-label">Giá dự đoán trung bình</div>
              </article>

              <article className="stat-card">
                <div className="stat-heading">
                  <span className="stat-icon">{'\uD83C\uDFAF'}</span>
                  <span>Độ chính xác R²</span>
                </div>
                <div className="stat-number">
                  {typeof bestR2 === 'number' ? `${(bestR2 * 100).toFixed(1)}%` : 'Demo'}
                </div>
                <div className="stat-label">
                  {modelInfo?.metadata?.winner ?? 'Chờ huấn luyện Dataset'}
                </div>
              </article>
            </section>

            <div className="dashboard-grid">
              <section className="panel" style={{ padding: 18 }}>
                <div className="panel-header" style={{ padding: '0 0 14px' }}>
                  <div>
                    <h3>Bảng đánh giá &amp; Đối sánh mô hình Hồi quy</h3>
                    <p>Kết quả thực nghiệm từ Jupyter Notebook / train_price_model.py</p>
                  </div>
                  <button className="secondary-button" onClick={handleReloadModel}>
                    Nạp lại mô hình (.pkl)
                  </button>
                </div>

                {reloadMsg && <div className="feedback feedback-success">{reloadMsg}</div>}

                <RegressionComparisonTable report={modelInfo?.algorithm_comparison} />

                {/* Segment Distribution */}
                <div style={{ marginTop: 20 }}>
                  <strong style={{ fontSize: 13, color: '#3b3151' }}>
                    Phân bố phân khúc giá đã dự đoán:
                  </strong>
                  <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {Object.entries(SEGMENT_META).map(([code, cfg]) => {
                      const count = records.filter((r) => r.segmentCode === code).length
                      const pct = records.length > 0 ? Math.round((count / records.length) * 100) : 0
                      return (
                        <div
                          key={code}
                          style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12 }}
                        >
                          <div
                            style={{
                              width: 11,
                              height: 11,
                              borderRadius: 3,
                              background: cfg.color,
                              flexShrink: 0,
                            }}
                          />
                          <span style={{ minWidth: 185, color: '#524a62' }}>{cfg.label}</span>
                          <div style={{ flex: 1, background: '#ebe7f3', borderRadius: 4, height: 8 }}>
                            <div
                              style={{
                                width: `${pct}%`,
                                background: cfg.color,
                                height: 8,
                                borderRadius: 4,
                                transition: 'width 0.4s ease',
                              }}
                            />
                          </div>
                          <span style={{ minWidth: 58, textAlign: 'right', color: '#756d86' }}>
                            {count} ({pct}%)
                          </span>
                        </div>
                      )
                    })}
                  </div>
                </div>
              </section>

              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h3>5 lượt dự đoán gần nhất</h3>
                    <p>Cập nhật theo thời gian thực</p>
                  </div>
                  <button className="text-button" onClick={() => setActiveMenu('history')}>
                    Xem tất cả <span>&rarr;</span>
                  </button>
                </div>
                <div className="activity-list">
                  {records.slice(0, 5).map((r) => (
                    <div className="activity-item" key={r.predictionId}>
                      <div className="activity-icon">{'\uD83D\uDCF1'}</div>
                      <div className="activity-content">
                        <strong>
                          {r.brand} {r.modelName || `${r.ramGb}GB/${r.storageGb}GB`}
                        </strong>
                        <span>
                          {formatUsd(r.predictedPriceUsd)} &middot; {r.segmentLabel}
                        </span>
                      </div>
                      <time>{formatDateTime(r.predictedAt)}</time>
                    </div>
                  ))}
                  {records.length === 0 && (
                    <div className="empty-state">Chưa có bản ghi dự đoán nào.</div>
                  )}
                </div>
              </section>
            </div>
          </>
        )}

        {/* ==================== TAB 5: SETTINGS & SWAGGER ==================== */}
        {activeMenu === 'settings' && (
          <section className="panel full-panel">
            <div className="panel-header panel-header-stackable">
              <div>
                <h3>Kiến trúc hệ thống &amp; Liên kết nhanh Swagger UI</h3>
                <p>Cấu trúc đồng bộ 3 dịch vụ: React Vite + ASP.NET Core 10 Swagger + Python Flask AI.</p>
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <a
                  className="primary-button"
                  href="http://127.0.0.1:5049/swagger"
                  target="_blank"
                  rel="noreferrer"
                >
                  Mở Backend Swagger (.NET + Python) &nearr;
                </a>
                <a
                  className="secondary-button"
                  href="http://127.0.0.1:5000/swagger"
                  target="_blank"
                  rel="noreferrer"
                >
                  Mở Python AI Swagger (5000) &nearr;
                </a>
              </div>
            </div>

            <dl className="settings-list">
              <div>
                <dt>Giao diện người dùng (Frontend)</dt>
                <dd>React 19, TypeScript, Vite, Tailwind CSS v4 (cổng 5173)</dd>
              </div>
              <div>
                <dt>Dịch vụ AI dự đoán giá</dt>
                <dd>
                  Python Flask, scikit-learn (Random Forest, Gradient Boosting, Ridge, Linear Regression) — cổng 5000 (
                  {pythonOnline ? 'Đang trực tuyến' : 'Chưa kết nối'})
                </dd>
              </div>
              <div>
                <dt>Trạng thái trọng số ML</dt>
                <dd>
                  {modelInfo?.model_ready
                    ? `Đã nạp models/regression/price_models_bundle.pkl (Winner: ${modelInfo.metadata?.winner})`
                    : 'Đang chạy Demo Baseline — Sẵn sàng nhận file CSV trong data/raw/'}
                </dd>
              </div>
              <div>
                <dt>API nghiệp vụ &amp; Swagger Gateway</dt>
                <dd>
                  ASP.NET Core 10 Clean Architecture + Dapper — cổng 5049 (
                  {dotnetConnected ? 'Đã kết nối SQL Server' : 'Chưa kết nối'})
                </dd>
              </div>
              <div>
                <dt>Cơ sở dữ liệu</dt>
                <dd>Microsoft SQL Server · Database: MobilePrice · Bảng: dbo.PricePredictions</dd>
              </div>
              <div>
                <dt>Quy trình nạp Dataset sau</dt>
                <dd>
                  1. Đặt <code>Mobiles Dataset (2025).csv</code> vào <code>data/raw/</code> &rarr; 2. Chạy{' '}
                  <code>notebooks/02_train_and_model_comparison.ipynb</code> (hoặc{' '}
                  <code>python train_price_model.py</code>) &rarr; 3. Bấm <strong>Nạp lại mô hình</strong> ở tab Thống kê.
                </dd>
              </div>
            </dl>
          </section>
        )}

        <footer className="footer">
          <span>MobilePrice ML &middot; Hệ thống dự đoán giá điện thoại thông minh</span>
          <span>Design by DangkhoiJR</span>
        </footer>
      </main>
    </div>
  )
}
