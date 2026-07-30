export type FieldValue = string | number | boolean | null | undefined

export interface ComplaintRecord {
  id?: string
  complaint_number?: string
  status?: string
  received_date?: string
  source_channel?: string
  customer_name?: string
  contact_name?: string
  contact_email?: string
  contact_phone?: string
  country?: string
  product_type?: string
  product_name?: string
  brand_name?: string
  dosage_form?: string
  strength?: string
  pharmacopeial_grade?: string
  batch_number?: string
  manufacturing_date?: string
  expiry_date?: string
  originating_site_block?: string
  impacted_non_product_materials?: string
  defect_category?: string
  complaint_description?: string
  discovery_date?: string
  discovery_location?: string
  affected_quantity?: string
  pack_details?: string
  packaging_type?: string
  container_count?: number
  storage_conditions?: string
  sample_available?: boolean | null
  photos_available?: boolean | null
  patient_exposure?: string
  adverse_event_reported?: boolean | null
}

export type Severity = 'critical' | 'major' | 'minor' | 'unknown'

export interface RiskAssessment {
  severity?: Severity | string
  complaint_summary?: string
  confidence?: string
  patient_impact?: string
  likelihood?: string
  detectability?: string
  exposure_status?: string
  uncertainty?: string
  regulatory_review?: string
  pv_referral?: string
  recall_assessment?: string
  next_action?: string
  rationale?: string[]
  immediate_controls?: string[]
  root_cause_hypotheses?: string[]
  capa_recommendations?: string[]
}

export interface CompletenessAssessment {
  score?: number
  status?: string
  missing_fields?: string[]
  questions?: string[]
  complete_fields?: string[]
}

export interface DuplicateCandidate {
  complaint_number: string
  similarity: number
  reason: string
}

export interface FieldChange {
  field: string
  label?: string
  before?: FieldValue
  after?: FieldValue
  source?: string
}

export interface TraceStep {
  node: string
  label?: string
  status?: 'complete' | 'running' | 'skipped'
  detail?: string
}

export interface ChatMessage {
  id: string
  role: 'assistant' | 'user'
  content: string
  timestamp: string
  attachment?: string
  changes?: FieldChange[]
}

export interface CopilotResponse {
  session_id: string
  complaint: ComplaintRecord
  assessment: RiskAssessment
  completeness: CompletenessAssessment
  duplicates: DuplicateCandidate[]
  changes: FieldChange[]
  assistant_message: string
  trace: Array<TraceStep | string>
  mode?: string
}

export interface SavedComplaintResponse {
  complaint: ComplaintRecord
  message?: string
}

export interface ApiHealth {
  status: string
  database: string
  ai_mode: string
  model: string
}
