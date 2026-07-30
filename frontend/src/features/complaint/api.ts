import type {
  ApiHealth,
  ComplaintRecord,
  CompletenessAssessment,
  CopilotResponse,
  DuplicateCandidate,
  FieldChange,
  RiskAssessment,
  SavedComplaintResponse,
  TraceStep,
} from '../../types'

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api'

interface RawComplaint {
  complaint_reference?: string | null
  received_date?: string | null
  received_via?: string | null
  complaint_source?: string | null
  customer_name?: string | null
  contact_person?: string | null
  customer_email?: string | null
  customer_phone?: string | null
  market_country?: string | null
  product_type?: string | null
  product_name?: string | null
  brand_name?: string | null
  dosage_form?: string | null
  product_strength?: string | null
  grade?: string | null
  batch_number?: string | null
  manufacturing_date?: string | null
  expiry_date?: string | null
  retest_date?: string | null
  pack_size?: string | null
  packaging_type?: string | null
  originating_site_block?: string | null
  impacted_non_product_materials?: string | null
  complaint_category?: string | null
  complaint_description?: string | null
  discovery_date?: string | null
  discovery_location?: string | null
  affected_quantity?: number | null
  quantity_unit?: string | null
  number_of_containers?: number | null
  storage_conditions?: string | null
  patient_exposure?: boolean | null
  adverse_event_reported?: boolean | null
  sample_available?: boolean | null
  photos_available?: boolean | null
  status?: string | null
}

interface RawRiskAssessment {
  provisional_severity?: string
  complaint_summary?: string
  confidence?: string
  patient_harm?: string
  likelihood_or_extent?: string
  detectability?: string
  exposure_status?: string
  uncertainty?: string
  regulatory_review?: string
  pv_referral?: string
  recall_assessment?: string
  next_action?: string
  rationale?: string[]
  immediate_actions?: string[]
  root_cause_recommendations?: Array<{ hypothesis: string }>
  capa_recommendations?: Array<{ action: string; action_type?: string }>
}

interface RawCompleteness {
  score?: number
  status?: string
  present_fields?: string[]
  missing_required?: string[]
  missing_recommended?: string[]
  follow_up_questions?: string[]
}

interface RawDuplicate {
  complaint_number: string
  similarity: number
  reasons?: string[]
}

interface RawTrace {
  node: string
  status?: string
  summary?: string
}

interface RawCopilotResponse {
  session_id: string
  complaint: RawComplaint
  assessment: RawRiskAssessment
  completeness: RawCompleteness
  duplicates?: RawDuplicate[]
  changes?: FieldChange[]
  assistant_message: string
  trace?: RawTrace[]
  mode?: string
}

interface RawSavedComplaint {
  complaint_number?: string
  complaint: RawComplaint
}

const fieldAliases: Record<string, keyof ComplaintRecord> = {
  complaint_reference: 'complaint_number',
  received_via: 'source_channel',
  complaint_source: 'source_channel',
  contact_person: 'contact_name',
  customer_email: 'contact_email',
  customer_phone: 'contact_phone',
  market_country: 'country',
  product_strength: 'strength',
  grade: 'pharmacopeial_grade',
  complaint_category: 'defect_category',
  pack_size: 'pack_details',
  packaging_type: 'pack_details',
}

const compact = (values: Array<string | undefined | null>) =>
  values.filter((value): value is string => Boolean(value?.trim())).join(' · ') || undefined

const normalizeComplaint = (
  raw: RawComplaint,
  savedComplaintNumber?: string,
): ComplaintRecord => {
  const affectedQuantity =
    raw.affected_quantity !== null && raw.affected_quantity !== undefined
      ? `${raw.affected_quantity}${raw.quantity_unit ? ` ${raw.quantity_unit}` : ''}`
      : undefined
  const containerCount = raw.number_of_containers
    ? `${raw.number_of_containers} container${raw.number_of_containers === 1 ? '' : 's'}`
    : undefined

  return {
    complaint_number: savedComplaintNumber ?? raw.complaint_reference ?? undefined,
    status: raw.status ?? undefined,
    received_date: raw.received_date ?? undefined,
    source_channel: raw.complaint_source ?? raw.received_via ?? undefined,
    customer_name: raw.customer_name ?? undefined,
    contact_name: raw.contact_person ?? undefined,
    contact_email: raw.customer_email ?? undefined,
    contact_phone: raw.customer_phone ?? undefined,
    country: raw.market_country ?? undefined,
    product_type: raw.product_type === 'Unknown' ? undefined : (raw.product_type ?? undefined),
    product_name: raw.product_name ?? undefined,
    brand_name: raw.brand_name ?? undefined,
    dosage_form: raw.dosage_form ?? undefined,
    strength: raw.product_strength ?? undefined,
    pharmacopeial_grade: raw.grade ?? undefined,
    batch_number: raw.batch_number ?? undefined,
    manufacturing_date: raw.manufacturing_date ?? undefined,
    expiry_date: raw.expiry_date ?? raw.retest_date ?? undefined,
    originating_site_block: raw.originating_site_block ?? undefined,
    impacted_non_product_materials: raw.impacted_non_product_materials ?? undefined,
    defect_category: raw.complaint_category ?? undefined,
    complaint_description: raw.complaint_description ?? undefined,
    discovery_date: raw.discovery_date ?? undefined,
    discovery_location: raw.discovery_location ?? undefined,
    affected_quantity: affectedQuantity,
    pack_details: compact([raw.pack_size, raw.packaging_type, containerCount]),
    packaging_type: raw.packaging_type ?? undefined,
    container_count: raw.number_of_containers ?? undefined,
    storage_conditions: raw.storage_conditions ?? undefined,
    sample_available: raw.sample_available,
    photos_available: raw.photos_available,
    patient_exposure:
      raw.patient_exposure === true
        ? 'Exposure reported'
        : raw.patient_exposure === false
          ? 'No exposure reported'
          : undefined,
    adverse_event_reported: raw.adverse_event_reported,
  }
}

const normalizeAssessment = (raw: RawRiskAssessment): RiskAssessment => ({
  severity: raw.provisional_severity?.toLowerCase(),
  complaint_summary: raw.complaint_summary,
  confidence: raw.confidence,
  patient_impact: raw.patient_harm,
  likelihood: raw.likelihood_or_extent,
  detectability: raw.detectability,
  exposure_status: raw.exposure_status,
  uncertainty: raw.uncertainty,
  regulatory_review: raw.regulatory_review,
  pv_referral: raw.pv_referral,
  recall_assessment: raw.recall_assessment,
  next_action: raw.next_action,
  rationale: raw.rationale ?? [],
  immediate_controls: raw.immediate_actions ?? [],
  root_cause_hypotheses: raw.root_cause_recommendations?.map((item) => item.hypothesis) ?? [],
  capa_recommendations:
    raw.capa_recommendations?.map((item) =>
      item.action_type ? `${item.action_type}: ${item.action}` : item.action,
    ) ?? [],
})

const normalizeCompleteness = (raw: RawCompleteness): CompletenessAssessment => ({
  score: raw.score ?? 0,
  status: raw.status,
  missing_fields: [...(raw.missing_required ?? []), ...(raw.missing_recommended ?? [])],
  questions: raw.follow_up_questions ?? [],
  complete_fields: raw.present_fields ?? [],
})

const normalizeDuplicates = (raw: RawDuplicate[] = []): DuplicateCandidate[] =>
  raw.map((candidate) => ({
    complaint_number: candidate.complaint_number,
    similarity: candidate.similarity,
    reason: candidate.reasons?.join(' ') ?? 'Similar complaint attributes were found.',
  }))

const normalizeChanges = (changes: FieldChange[] = []): FieldChange[] => {
  const normalized = changes.map((change) => ({
    ...change,
    field: fieldAliases[change.field] ?? change.field,
    label: (fieldAliases[change.field] ?? change.field).replaceAll('_', ' '),
  }))

  return Array.from(
    new Map(normalized.map((change) => [change.field, change])).values(),
  )
}

const traceLabels: Record<string, string> = {
  route_intent: 'Route',
  extract_fields: 'Extract',
  risk_triage: 'Risk',
  completeness_check: 'Check',
  duplicate_check: 'Duplicates',
  investigation_support: 'Investigate',
  compose_response: 'Respond',
}

const normalizeTrace = (raw: RawTrace[] = []): TraceStep[] =>
  raw.map((step) => ({
    node: step.node,
    label: traceLabels[step.node] ?? step.node.replaceAll('_', ' '),
    status: step.status === 'skipped' ? 'skipped' : 'complete',
    detail: step.summary,
  }))

const normalizeCopilotResponse = (raw: RawCopilotResponse): CopilotResponse => ({
  session_id: raw.session_id,
  complaint: normalizeComplaint(raw.complaint),
  assessment: normalizeAssessment(raw.assessment),
  completeness: normalizeCompleteness(raw.completeness),
  duplicates: normalizeDuplicates(raw.duplicates),
  changes: normalizeChanges(raw.changes),
  assistant_message: raw.assistant_message,
  trace: normalizeTrace(raw.trace),
  mode:
    raw.mode === 'groq' ? 'Groq' : raw.mode === 'groq_fallback' ? 'Groq fallback' : 'Demo',
})

async function responseJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const data = (await response.json()) as { detail?: string; message?: string }
      detail = data.detail ?? data.message ?? detail
    } catch {
      // Preserve the status-based message when the body is not JSON.
    }
    throw new Error(detail)
  }
  return (await response.json()) as T
}

export async function sendCopilotMessage(
  message: string,
  sessionId?: string,
): Promise<CopilotResponse> {
  const response = await fetch(`${API_BASE}/copilot/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, session_id: sessionId }),
  })
  return normalizeCopilotResponse(await responseJson<RawCopilotResponse>(response))
}

export async function uploadComplaintDocument(
  file: File,
  sessionId?: string,
): Promise<CopilotResponse> {
  const body = new FormData()
  body.append('file', file)
  if (sessionId) body.append('session_id', sessionId)

  const response = await fetch(`${API_BASE}/copilot/upload`, {
    method: 'POST',
    body,
  })
  return normalizeCopilotResponse(await responseJson<RawCopilotResponse>(response))
}

export async function saveComplaint(sessionId: string): Promise<SavedComplaintResponse> {
  const response = await fetch(`${API_BASE}/complaints/${sessionId}/save`, {
    method: 'POST',
  })
  const raw = await responseJson<RawSavedComplaint>(response)
  return {
    complaint: normalizeComplaint(raw.complaint, raw.complaint_number),
    message: 'Complaint draft saved for QA review.',
  }
}

export async function getApiHealth(): Promise<ApiHealth> {
  const response = await fetch(`${API_BASE}/health`, {
    signal: AbortSignal.timeout(5000),
  })
  return responseJson<ApiHealth>(response)
}
