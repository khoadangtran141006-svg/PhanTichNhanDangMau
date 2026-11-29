export type PhoneSpecInput = {
  brand: string
  model_name?: string | null
  processor_brand: string
  ram_gb: number
  storage_gb: number
  battery_mah: number
  screen_inches: number
  back_cam_mp: number
  front_cam_mp: number
  weight_g: number
  launched_year: number
  note?: string | null
}

export type PresetPhone = {
  id: string
  label: string
  spec: PhoneSpecInput
}

export type SpecOptionsResponse = {
  status: string
  brands: string[]
  processor_brands: string[]
  ram_options: number[]
  storage_options: number[]
  year_options: number[]
  usd_to_vnd_rate: number
  presets: PresetPhone[]
}

export type ModelComparisonItem = {
  algorithm_key: string
  algorithm_label: string
  predicted_price_usd: number
  predicted_price_vnd: number
  segment_code: string
  segment_label: string
  r2_score?: number | null
  is_primary: boolean
}

export type HoldoutMetric = {
  rmse: number
  mae: number
  mape_pct: number
  r2: number
  train_seconds?: number
  ms_per_sample?: number
}

export type CvMetric = {
  r2_mean: number
  r2_std: number
  rmse_mean: number
  mae_mean: number
  ms_per_sample: number
}

export type AlgorithmComparisonReport = {
  winner: string
  trained_at: string
  dataset_file: string
  total_samples: number
  train_samples: number
  test_samples: number
  holdout_metrics: Record<string, HoldoutMetric>
  cross_validation?: {
    folds: number
    summary: Record<string, CvMetric>
  }
}

export type PredictionApiResult = {
  status: string
  spec: PhoneSpecInput
  predicted_price_usd: number
  predicted_price_vnd: number
  price_range_usd: {
    min: number
    max: number
  }
  segment_code: string
  segment_label: string
  algorithm: string
  algorithm_label: string
  confidence_score: number
  model_mode: 'trained_ml' | 'demo_baseline'
  model_ready: boolean
  comparisons: ModelComparisonItem[]
  algorithm_comparison?: AlgorithmComparisonReport | null
  database_saved?: boolean
  database_message?: string | null
}

export type PricePredictionDto = {
  predictionId: number
  brand: string
  modelName?: string | null
  processorBrand: string
  ramGb: number
  storageGb: number
  batteryMah: number
  screenInches: number
  backCamMp: number
  frontCamMp: number
  weightG: number
  launchedYear: number
  predictedPriceUsd: number
  predictedPriceVnd: number
  minPriceUsd?: number | null
  maxPriceUsd?: number | null
  segmentCode: string
  segmentLabel: string
  algorithm: string
  confidenceScore: number
  predictedAt: string
  note?: string | null
  createdAt?: string
}

export type PricePredictionStats = {
  totalPredictions: number
  todayPredictions: number
  averagePriceUsd: number
  averagePriceVnd: number
  averageConfidence: number
  topBrand?: string | null
}

export type ModelInfoResponse = {
  status: string
  model_ready: boolean
  model_mode: 'trained_ml' | 'demo_baseline'
  metadata?: {
    winner?: string
    trained_at?: string
    dataset_file?: string
    total_samples?: number
    train_samples?: number
    test_samples?: number
    best_metrics?: HoldoutMetric
  } | null
  algorithm_comparison?: AlgorithmComparisonReport | null
  note?: string
}

export type BatchPredictionItem = {
  row_index: number
  brand: string
  model_name?: string | null
  processor_brand: string
  ram_gb: number
  storage_gb: number
  battery_mah: number
  screen_inches: number
  launched_year: number
  actual_price_usd?: number | null
  predicted_price_usd: number
  predicted_price_vnd: number
  segment_code: string
  segment_label: string
  algorithm: string
}

export type BatchPredictionResponse = {
  status: string
  filename: string
  total_rows: number
  model_mode: 'trained_ml' | 'demo_baseline'
  summary: {
    min_price_usd: number
    max_price_usd: number
    avg_price_usd: number
  }
  items: BatchPredictionItem[]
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
    throw new Error(
      data.message || data.title || 'Yêu cầu thất bại (HTTP ' + response.status + ').',
    )
  }
  return body as T
}

export async function fetchSpecOptions(): Promise<SpecOptionsResponse> {
  const response = await fetch('/python-api/options', {
    headers: { Accept: 'application/json' },
  })
  return readResponse<SpecOptionsResponse>(response)
}

export async function fetchModelInfo(): Promise<ModelInfoResponse> {
  const response = await fetch('/python-api/model-info', {
    headers: { Accept: 'application/json' },
  })
  return readResponse<ModelInfoResponse>(response)
}

export async function reloadPythonModel(): Promise<{
  status: string
  model_ready: boolean
  model_mode: string
  message: string
}> {
  const response = await fetch('/python-api/reload-model', {
    method: 'POST',
    headers: { Accept: 'application/json' },
  })
  return readResponse(response)
}

export async function predictPreview(spec: PhoneSpecInput): Promise<PredictionApiResult> {
  const response = await fetch('/python-api/predict-preview', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(spec),
  })
  return readResponse<PredictionApiResult>(response)
}

export async function predictAndSavePrice(spec: PhoneSpecInput): Promise<PredictionApiResult> {
  const response = await fetch('/python-api/predict-price', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(spec),
  })
  return readResponse<PredictionApiResult>(response)
}

export async function predictBatchCsv(file: File): Promise<BatchPredictionResponse> {
  const form = new FormData()
  form.append('file', file, file.name)
  const response = await fetch('/python-api/predict-batch', {
    method: 'POST',
    body: form,
  })
  return readResponse<BatchPredictionResponse>(response)
}

export async function fetchMemoryPredictions(): Promise<PricePredictionDto[]> {
  const response = await fetch('/python-api/predictions', {
    headers: { Accept: 'application/json' },
  })
  const data = await readResponse<{ predictions?: PricePredictionDto[] }>(response)
  return Array.isArray(data.predictions) ? data.predictions : []
}

export async function fetchPricePredictions(
  search?: string,
  segment?: string,
): Promise<PricePredictionDto[]> {
  const params = new URLSearchParams()
  if (search) params.set('search', search)
  if (segment && segment !== 'ALL') params.set('segment', segment)
  const query = params.toString()
  const url = query
    ? '/backend-api/PricePredictions?' + query
    : '/backend-api/PricePredictions'
  const response = await fetch(url, { headers: { Accept: 'application/json' } })
  const result = await readResponse<unknown>(response)
  if (!Array.isArray(result)) {
    throw new Error('Dữ liệu từ .NET Backend không đúng định dạng.')
  }
  return result as PricePredictionDto[]
}

export async function fetchPriceStats(): Promise<PricePredictionStats> {
  const response = await fetch('/backend-api/PricePredictions/stats', {
    headers: { Accept: 'application/json' },
  })
  return readResponse<PricePredictionStats>(response)
}

export async function deletePricePrediction(id: number): Promise<void> {
  const response = await fetch('/backend-api/PricePredictions/' + id, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  })
  await readResponse<unknown>(response)
}
