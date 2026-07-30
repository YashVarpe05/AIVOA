import { createAsyncThunk, createSlice, nanoid, type PayloadAction } from '@reduxjs/toolkit'
import type {
  ChatMessage,
  ComplaintRecord,
  CompletenessAssessment,
  CopilotResponse,
  DuplicateCandidate,
  RiskAssessment,
  TraceStep,
} from '../../types'
import {
  getApiHealth,
  saveComplaint,
  sendCopilotMessage,
  uploadComplaintDocument,
} from './api'

type WorkspaceTab = 'record' | 'copilot'

interface ComplaintState {
  sessionId?: string
  complaint: ComplaintRecord
  assessment: RiskAssessment
  completeness: CompletenessAssessment
  duplicates: DuplicateCandidate[]
  messages: ChatMessage[]
  trace: TraceStep[]
  changedFields: string[]
  mode: string
  model?: string
  isProcessing: boolean
  isSaving: boolean
  error?: string
  savedNotice?: string
  activeTab: WorkspaceTab
}

const initialState: ComplaintState = {
  complaint: {},
  assessment: { severity: 'unknown' },
  completeness: { score: 0, status: 'Not assessed', missing_fields: [] },
  duplicates: [],
  messages: [
    {
      id: 'welcome',
      role: 'assistant',
      content:
        'Describe the customer complaint or upload a PDF or email. I’ll extract the facts, update the controlled record, and prepare a provisional risk assessment for QA review.',
      timestamp: new Date().toISOString(),
    },
  ],
  trace: [],
  changedFields: [],
  mode: 'Connecting',
  isProcessing: false,
  isSaving: false,
  activeTab: 'record',
}

const normalizeTrace = (trace: CopilotResponse['trace']): TraceStep[] =>
  trace.map((step) =>
    typeof step === 'string' ? { node: step, label: step, status: 'complete' } : step,
  )

const applyResponse = (state: ComplaintState, response: CopilotResponse) => {
  state.sessionId = response.session_id
  state.complaint = response.complaint ?? {}
  state.assessment = response.assessment ?? { severity: 'unknown' }
  state.completeness = response.completeness ?? { score: 0, status: 'Not assessed' }
  state.duplicates = response.duplicates ?? []
  state.trace = normalizeTrace(response.trace ?? [])
  state.changedFields = (response.changes ?? []).map((change) => change.field)
  state.mode = response.mode ?? 'Groq'
  state.messages.push({
    id: nanoid(),
    role: 'assistant',
    content: response.assistant_message,
    timestamp: new Date().toISOString(),
    changes: response.changes,
  })
}

export const submitPrompt = createAsyncThunk(
  'complaint/submitPrompt',
  async ({ message, sessionId }: { message: string; sessionId?: string }) =>
    sendCopilotMessage(message, sessionId),
)

export const submitDocument = createAsyncThunk(
  'complaint/submitDocument',
  async ({ file, sessionId }: { file: File; sessionId?: string }) =>
    uploadComplaintDocument(file, sessionId),
)

export const persistComplaint = createAsyncThunk(
  'complaint/persistComplaint',
  async (sessionId: string) => saveComplaint(sessionId),
)

export const checkApiHealth = createAsyncThunk(
  'complaint/checkApiHealth',
  async () => getApiHealth(),
)

const complaintSlice = createSlice({
  name: 'complaint',
  initialState,
  reducers: {
    addUserMessage: {
      reducer: (state, action: PayloadAction<ChatMessage>) => {
        state.messages.push(action.payload)
        state.error = undefined
        state.savedNotice = undefined
      },
      prepare: (content: string, attachment?: string) => ({
        payload: {
          id: nanoid(),
          role: 'user' as const,
          content,
          attachment,
          timestamp: new Date().toISOString(),
        },
      }),
    },
    clearError: (state) => {
      state.error = undefined
    },
    clearChangedFields: (state) => {
      state.changedFields = []
    },
    setActiveTab: (state, action: PayloadAction<WorkspaceTab>) => {
      state.activeTab = action.payload
    },
    resetWorkspace: () => initialState,
  },
  extraReducers: (builder) => {
    builder
      .addCase(checkApiHealth.fulfilled, (state, action) => {
        state.mode = action.payload.ai_mode === 'groq' ? 'Groq' : 'Demo'
        state.model = action.payload.model
      })
      .addCase(checkApiHealth.rejected, (state) => {
        state.mode = 'Offline'
        state.model = undefined
      })
      .addCase(submitPrompt.pending, (state) => {
        state.isProcessing = true
        state.error = undefined
        state.trace = [
          { node: 'route', label: 'Understanding request', status: 'running' },
        ]
      })
      .addCase(submitPrompt.fulfilled, (state, action) => {
        state.isProcessing = false
        applyResponse(state, action.payload)
      })
      .addCase(submitPrompt.rejected, (state, action) => {
        state.isProcessing = false
        state.trace = []
        state.error =
          action.error.message ??
          'The copilot could not process this message. Check the API and try again.'
      })
      .addCase(submitDocument.pending, (state) => {
        state.isProcessing = true
        state.error = undefined
        state.trace = [
          { node: 'document', label: 'Reading document', status: 'running' },
        ]
      })
      .addCase(submitDocument.fulfilled, (state, action) => {
        state.isProcessing = false
        applyResponse(state, action.payload)
      })
      .addCase(submitDocument.rejected, (state, action) => {
        state.isProcessing = false
        state.trace = []
        state.error =
          action.error.message ??
          'The document could not be read. Upload a PDF, email, or text file and try again.'
      })
      .addCase(persistComplaint.pending, (state) => {
        state.isSaving = true
        state.error = undefined
      })
      .addCase(persistComplaint.fulfilled, (state, action) => {
        state.isSaving = false
        state.complaint = action.payload.complaint
        state.savedNotice = action.payload.message ?? 'Complaint draft saved for QA review.'
      })
      .addCase(persistComplaint.rejected, (state, action) => {
        state.isSaving = false
        state.error =
          action.error.message ?? 'The complaint could not be saved. Please try again.'
      })
  },
})

export const {
  addUserMessage,
  clearError,
  clearChangedFields,
  resetWorkspace,
  setActiveTab,
} = complaintSlice.actions
export default complaintSlice.reducer
