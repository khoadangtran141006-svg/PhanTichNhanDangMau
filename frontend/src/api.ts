export type SampleImageItem = {
  id: string
  filename: string
  label: string
  expected_class: 'phone' | 'no_phone'
}

export type DatasetStatusResponse = {
  status: string
  dataset: {
    ready: boolean
    total_images: number
    phone_count: number
    no_phone_count: number
    original_classes: Record<string, number>
    raw_dir: string
  }
  samples: SampleImageItem[]
}

export type FeatureBreakdown = {
  total_dimension: number
  hog_dim: number
  lbp_dim: number
  color_dim: number
  hog_energy_pct: number
  lbp_energy_pct: number
  color_energy_pct: number
  hog_mean: number
  lbp_entropy: number
  dark_pixel_ratio: number
}

export type PreprocessingStages = {
  resized_128: string
  grayscale: string
  equalized_hist: string
  hog_gradient_preview: string
}

export type AlgorithmComparisonRow = {
  algorithm_key: string
  algorithm_label: string
  predicted_class: number
  predicted_label: 'phone' | 'no_phone'
  status_label: string
  phone_probability: number
  confidence_score: number
  f1_score?: number | null
  accuracy?: number | null
  is_primary: boolean
}

export type HoldoutClassifierMetric = {
  accuracy: number
  precision: number
  recall: number
  f1_score: number
  roc_auc: number
  specificity: number
  train_seconds?: number
  ms_per_sample?: number
}

export type CvClassifierMetric = {
  accuracy_mean: number
  accuracy_std: number
  f1_mean: number
  f1_std: number
  recall_mean?: number
  ms_per_sample?: number
}

export type TwoCriteriaScore = {
  criterion_1_detection_quality: number
  criterion_2_speed_efficiency: number
  composite_score: number
}

export type AlgorithmComparisonReport = {
  winner: string
  trained_at: string
  dataset_name: string
  total_samples: number
  train_samples: number
  test_samples: number
  phone_samples: number
  no_phone_samples: number
  holdout_metrics: Record<string, HoldoutClassifierMetric>
  confusion_matrices: Record<string, number[][]>
  two_criteria_ranking?: {
    winner: string
    criteria_description: {
      criterion_1: string
      criterion_2: string
    }
    scores: Record<string, TwoCriteriaScore>
  }
  cross_validation?: {
    folds: number
    summary: Record<string, CvClassifierMetric>
  }
}

export type ImagePredictionResult = {
  status: string
  predicted_class: number
  predicted_label: 'phone' | 'no_phone'
  status_label: string
  phone_detected: boolean
  phone_probability: number
  confidence_score: number
  algorithm: string
  algorithm_label: string
  model_mode: 'trained_ml' | 'demo_baseline'
  model_ready: boolean
  processing_ms: number
  original_resolution: { height: number; width: number }
  preprocessed_size: { width: number; height: number }
  feature_breakdown: FeatureBreakdown
  preprocessing_stages?: PreprocessingStages
  comparisons: AlgorithmComparisonRow[]
  algorithm_comparison?: AlgorithmComparisonReport | null
  database_saved?: boolean
  database_message?: string | null
  request_meta?: {
    image_name?: string | null
    student_code?: string | null
    session_name?: string | null
    source_type?: string
    note?: string | null
    detected_at?: string
  }
}

export type BatchImageItem = {
  index: number
  image_name: string
  predicted_class?: number
  predicted_label?: 'phone' | 'no_phone'
  status_label?: string
  phone_probability?: number
  confidence_score?: number
  algorithm?: string
  processing_ms?: number
  error?: string
}

export type BatchPredictionResponse = {
  status: string
  total_uploaded: number
  valid_processed: number
  model_mode: 'trained_ml' | 'demo_baseline'
  summary: {
    phone_detected_count: number
    no_phone_count: number
    phone_violation_rate_pct: number
  }
  items: BatchImageItem[]
}

export type ModelInfoResponse = {
  status: string
  model_ready: boolean
  model_mode: 'trained_ml' | 'demo_baseline'
  winner: string
  metadata?: {
    winner?: string
    trained_at?: string
    dataset_name?: string
    total_samples?: number
    train_samples?: number
    test_samples?: number
    phone_samples?: number
    no_phone_samples?: number
  } | null
  algorithm_comparison?: AlgorithmComparisonReport | null
  note?: string
}

export type PhoneDetectionDto = {
  detectionId: number
  studentCode?: string | null
  sessionName?: string | null
  sourceType: string
  imageName?: string | null
  predictedLabel: string
  predictedClass: number
  statusLabel: string
  phoneProbability: number
  confidenceScore: number
  algorithm: string
  featureDimension: number
  processingMs: number
  detectedAt: string
  note?: string | null
}

export type PhoneDetectionStats = {
  totalDetections: number
  phoneDetectedCount: number
  noPhoneCount: number
  violationRatePct: number
  averageConfidence: number
  averageProcessingMs: number
}

async function readResponse<T>(response: Response): Promise<T> {
  const text = await response.text()
  let body: unknown = {}
  if (text) {
    try {
      body = JSON.parse(text)
    } catch {
      body = { message: text }
    }
  }
  if (!response.ok) {
    const data = body as { message?: string; title?: string }
    throw new Error(data.message || data.title || `Yêu cầu thất bại (HTTP ${response.status}).`)
  }
  return body as T
}

export async function fetchDatasetStatus(): Promise<DatasetStatusResponse> {
  const res = await fetch('/python-api/dataset-status', { headers: { Accept: 'application/json' } })
  return readResponse<DatasetStatusResponse>(res)
}

export async function fetchModelInfo(): Promise<ModelInfoResponse> {
  const res = await fetch('/python-api/model-info', { headers: { Accept: 'application/json' } })
  return readResponse<ModelInfoResponse>(res)
}

export async function reloadPythonModel(): Promise<{
  status: string
  model_ready: boolean
  model_mode: string
  winner: string
  message: string
}> {
  const res = await fetch('/python-api/reload-model', {
    method: 'POST',
    headers: { Accept: 'application/json' },
  })
  return readResponse(res)
}

export async function predictBuiltinSample(
  sampleId: string,
  saveDb: boolean,
): Promise<ImagePredictionResult> {
  const res = await fetch(`/python-api/predict-sample/${encodeURIComponent(sampleId)}?save_db=${saveDb}`, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  })
  return readResponse<ImagePredictionResult>(res)
}

export async function predictUploadedImage(
  file: File,
  meta: { studentCode?: string; sessionName?: string; note?: string },
  saveToDb: boolean,
): Promise<ImagePredictionResult> {
  const form = new FormData()
  form.append('file', file, file.name)
  if (meta.studentCode) form.append('student_code', meta.studentCode)
  if (meta.sessionName) form.append('session_name', meta.sessionName)
  if (meta.note) form.append('note', meta.note)
  form.append('source_type', 'upload')
  form.append('include_visuals', 'true')

  const endpoint = saveToDb ? '/python-api/predict-image' : '/python-api/predict-preview'
  const res = await fetch(endpoint, { method: 'POST', body: form })
  return readResponse<ImagePredictionResult>(res)
}

export async function predictWebcamBase64(
  imageBase64: string,
  meta: { studentCode?: string; sessionName?: string; note?: string },
  saveToDb: boolean,
): Promise<ImagePredictionResult> {
  const endpoint = saveToDb ? '/python-api/predict-image' : '/python-api/predict-preview'
  const res = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({
      image_base64: imageBase64,
      image_name: `webcam_${Date.now()}.jpg`,
      student_code: meta.studentCode || undefined,
      session_name: meta.sessionName || 'Giám sát Webcam Realtime',
      source_type: 'webcam',
      note: meta.note || undefined,
      include_visuals: false,
    }),
  })
  return readResponse<ImagePredictionResult>(res)
}

export async function predictBatchImages(files: File[]): Promise<BatchPredictionResponse> {
  const form = new FormData()
  for (const f of files) {
    form.append('files', f, f.name)
  }
  const res = await fetch('/python-api/predict-batch', { method: 'POST', body: form })
  return readResponse<BatchPredictionResponse>(res)
}

export async function fetchDetections(
  search?: string,
  label?: string,
): Promise<{ items: PhoneDetectionDto[]; fromBackend: boolean }> {
  const params = new URLSearchParams()
  if (search) params.set('search', search)
  if (label) params.set('label', label)
  const qs = params.toString() ? `?${params.toString()}` : ''

  try {
    const res = await fetch(`/backend-api/PhoneDetections${qs}`, {
      headers: { Accept: 'application/json' },
    })
    const list = await readResponse<PhoneDetectionDto[]>(res)
    return { items: list, fromBackend: true }
  } catch {
    const fallbackRes = await fetch('/python-api/predictions', {
      headers: { Accept: 'application/json' },
    })
    const mem = await readResponse<{
      items: Array<{
        image_name?: string
        student_code?: string
        session_name?: string
        source_type?: string
        predicted_class: number
        predicted_label: string
        status_label: string
        phone_probability: number
        confidence_score: number
        algorithm: string
        processing_ms: number
        detected_at: string
        note?: string
      }>
    }>(fallbackRes)

    let mapped: PhoneDetectionDto[] = (mem.items || []).map((m, idx) => ({
      detectionId: idx + 1,
      studentCode: m.student_code,
      sessionName: m.session_name,
      sourceType: m.source_type || 'upload',
      imageName: m.image_name,
      predictedLabel: m.predicted_label,
      predictedClass: m.predicted_class,
      statusLabel: m.status_label,
      phoneProbability: m.phone_probability,
      confidenceScore: m.confidence_score,
      algorithm: m.algorithm,
      featureDimension: 2164,
      processingMs: m.processing_ms,
      detectedAt: m.detected_at,
      note: m.note,
    }))

    if (label) {
      mapped = mapped.filter((x) => x.predictedLabel === label)
    }
    if (search) {
      const q = search.toLowerCase()
      mapped = mapped.filter(
        (x) =>
          (x.studentCode || '').toLowerCase().includes(q) ||
          (x.sessionName || '').toLowerCase().includes(q) ||
          (x.imageName || '').toLowerCase().includes(q) ||
          (x.note || '').toLowerCase().includes(q),
      )
    }
    return { items: mapped, fromBackend: false }
  }
}

export async function fetchDetectionStats(): Promise<PhoneDetectionStats | null> {
  try {
    const res = await fetch('/backend-api/PhoneDetections/stats', {
      headers: { Accept: 'application/json' },
    })
    return await readResponse<PhoneDetectionStats>(res)
  } catch {
    return null
  }
}

export async function deleteDetection(id: number): Promise<void> {
  const res = await fetch(`/backend-api/PhoneDetections/${id}`, { method: 'DELETE' })
  await readResponse(res)
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const res = await fetch('/backend-api/health')
    return res.ok
  } catch {
    return false
  }
}
