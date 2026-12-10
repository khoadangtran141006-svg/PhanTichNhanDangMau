export type EmailInputPayload = {
  sender?: string
  subject?: string
  body: string
  note?: string
}

export type PresetEmailItem = {
  id: string
  label: string
  expected: 'spam' | 'ham'
  email: EmailInputPayload
}

export type ModelComparisonRow = {
  algorithm_key: string
  algorithm_label: string
  predicted_class: number
  predicted_label: 'spam' | 'ham'
  spam_probability: number
  confidence_score: number
  risk_code: string
  risk_label: string
  f1_score?: number | null
  accuracy?: number | null
  is_primary: boolean
}

export type HoldoutMetric = {
  accuracy: number
  precision: number
  recall: number
  f1_score: number
  roc_auc: number
  train_seconds?: number
  ms_per_sample?: number
}

export type AlgorithmComparisonReport = {
  status?: string
  winner: string
  trained_at: string
  dataset_file: string
  total_samples: number
  train_samples: number
  test_samples: number
  spam_samples: number
  ham_samples: number
  vocab_size: number
  holdout_metrics: Record<string, HoldoutMetric>
  confusion_matrices: Record<string, number[][]>
  cross_validation?: {
    folds: number
    summary: Record<
      string,
      { f1_mean: number; f1_std: number; accuracy_mean: number; accuracy_std: number }
    >
  }
}

export type EmailPredictionResult = {
  status: string
  sender?: string | null
  subject?: string | null
  clean_text_preview: string
  predicted_class: number
  predicted_label: 'spam' | 'ham'
  is_spam: boolean
  spam_probability: number
  confidence_score: number
  risk_code: string
  risk_label: string
  algorithm: string
  algorithm_label: string
  model_mode: 'trained_ml' | 'trained_ml_oov_fallback' | 'demo_baseline'
  model_ready: boolean
  processing_ms: number
  signals: {
    char_length: number
    word_count: number
    url_count: number
    exclamation_count: number
    currency_count: number
    uppercase_ratio: number
    matched_spam_keywords: string[]
  }
  top_tfidf_terms: Array<{ term: string; tfidf_weight: number }>
  comparisons: ModelComparisonRow[]
  algorithm_comparison?: AlgorithmComparisonReport | null
  database_saved?: boolean
  database_message?: string | null
}

export type BatchEmailItem = {
  row_index: number
  text_preview: string
  actual_label?: string | null
  predicted_label: 'spam' | 'ham'
  predicted_class: number
  spam_probability: number
  confidence_score: number
  risk_label: string
  algorithm: string
}

export type BatchPredictionResponse = {
  status: string
  filename: string
  total_rows: number
  model_mode: 'trained_ml' | 'trained_ml_oov_fallback' | 'demo_baseline'
  summary: {
    spam_count: number
    ham_count: number
    spam_rate_pct: number
  }
  items: BatchEmailItem[]
}

export type ModelInfoResponse = {
  status: string
  model_ready: boolean
  model_mode: 'trained_ml' | 'trained_ml_oov_fallback' | 'demo_baseline'
  winner: string
  raw_csv_files: string[]
  metadata?: {
    winner?: string
    trained_at?: string
    dataset_file?: string
    total_samples?: number
    train_samples?: number
    test_samples?: number
    spam_samples?: number
    ham_samples?: number
    vocab_size?: number
  } | null
  algorithm_comparison?: AlgorithmComparisonReport | null
  note?: string
}

export type SpamPredictionDto = {
  predictionId: number
  sender?: string | null
  subject?: string | null
  bodyPreview: string
  predictedLabel: string
  predictedClass: number
  spamProbability: number
  confidenceScore: number
  riskCode: string
  riskLabel: string
  algorithm: string
  processingMs: number
  predictedAt: string
  note?: string | null
}

export type SpamPredictionStats = {
  totalPredictions: number
  spamCount: number
  hamCount: number
  spamRatePct: number
  averageConfidence: number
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

export async function fetchSamples(): Promise<{ presets: PresetEmailItem[] }> {
  const res = await fetch('/python-api/samples', { headers: { Accept: 'application/json' } })
  return readResponse<{ presets: PresetEmailItem[] }>(res)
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

export async function predictEmail(
  payload: EmailInputPayload,
  saveToDb: boolean,
): Promise<EmailPredictionResult> {
  const endpoint = saveToDb ? '/python-api/predict-email' : '/python-api/predict-preview'
  const res = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(payload),
  })
  return readResponse<EmailPredictionResult>(res)
}

export async function predictBatchCsv(file: File): Promise<BatchPredictionResponse> {
  const form = new FormData()
  form.append('file', file, file.name)
  const res = await fetch('/python-api/predict-batch', { method: 'POST', body: form })
  return readResponse<BatchPredictionResponse>(res)
}

export async function fetchSpamHistory(
  search?: string,
  label?: string,
): Promise<{ items: SpamPredictionDto[]; fromBackend: boolean }> {
  const params = new URLSearchParams()
  if (search) params.set('search', search)
  if (label) params.set('label', label)
  const qs = params.toString() ? `?${params.toString()}` : ''

  try {
    const res = await fetch(`/backend-api/SpamPredictions${qs}`, {
      headers: { Accept: 'application/json' },
    })
    const list = await readResponse<SpamPredictionDto[]>(res)
    return { items: list, fromBackend: true }
  } catch {
    const fallback = await fetch('/python-api/predictions', {
      headers: { Accept: 'application/json' },
    })
    const mem = await readResponse<{
      items: Array<{
        sender?: string
        subject?: string
        body_preview: string
        predicted_class: number
        predicted_label: string
        spam_probability: number
        confidence_score: number
        risk_code: string
        risk_label: string
        algorithm: string
        predicted_at: string
        note?: string
      }>
    }>(fallback)
    let mapped: SpamPredictionDto[] = (mem.items || []).map((m, idx) => ({
      predictionId: idx + 1,
      sender: m.sender,
      subject: m.subject,
      bodyPreview: m.body_preview,
      predictedLabel: m.predicted_label,
      predictedClass: m.predicted_class,
      spamProbability: m.spam_probability,
      confidenceScore: m.confidence_score,
      riskCode: m.risk_code,
      riskLabel: m.risk_label,
      algorithm: m.algorithm,
      processingMs: 0,
      predictedAt: m.predicted_at,
      note: m.note,
    }))
    if (label) mapped = mapped.filter((x) => x.predictedLabel === label)
    if (search) {
      const q = search.toLowerCase()
      mapped = mapped.filter(
        (x) =>
          (x.sender || '').toLowerCase().includes(q) ||
          (x.subject || '').toLowerCase().includes(q) ||
          x.bodyPreview.toLowerCase().includes(q),
      )
    }
    return { items: mapped, fromBackend: false }
  }
}

export async function fetchSpamStats(): Promise<SpamPredictionStats | null> {
  try {
    const res = await fetch('/backend-api/SpamPredictions/stats', {
      headers: { Accept: 'application/json' },
    })
    return await readResponse<SpamPredictionStats>(res)
  } catch {
    return null
  }
}

export async function deleteSpamPrediction(id: number): Promise<void> {
  const res = await fetch(`/backend-api/SpamPredictions/${id}`, { method: 'DELETE' })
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
