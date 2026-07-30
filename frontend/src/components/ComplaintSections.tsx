import { ChevronRight } from 'lucide-react'
import type { ComplaintRecord } from '../types'
import { FormSection } from './FormSection'
import { RecordField } from './RecordField'

interface SectionProps {
  complaint: ComplaintRecord
  changedFields: string[]
}

const includesAny = (changedFields: string[], ...fields: string[]) =>
  fields.some((field) => changedFields.includes(field))

const pluralizePackaging = (packaging: string, count: number) => {
  if (count === 1 || packaging.endsWith('s')) return packaging
  return `${packaging}s`
}

export function OriginCustomerSection({ complaint, changedFields }: SectionProps) {
  return (
    <FormSection
      number="1"
      title="Origin & customer details"
      description="Reporter and intake details captured from the source complaint."
      headingId="origin-heading"
    >
      <RecordField
        field="source_channel"
        label="Complaint source"
        value={complaint.source_channel}
        changed={includesAny(changedFields, 'source_channel')}
      />
      <RecordField
        field="customer_name"
        label="Customer name"
        value={complaint.customer_name}
        changed={includesAny(changedFields, 'customer_name')}
      />
    </FormSection>
  )
}

export function ProductBatchSection({ complaint, changedFields }: SectionProps) {
  const strengthOrGrade = complaint.strength ?? complaint.pharmacopeial_grade
  const containerDetails =
    complaint.container_count && complaint.packaging_type
      ? `${complaint.container_count} ${pluralizePackaging(complaint.packaging_type, complaint.container_count)}`
      : complaint.packaging_type
        ? complaint.packaging_type
        : complaint.container_count
          ? `${complaint.container_count} containers`
          : undefined
  const affectedQuantity = complaint.affected_quantity
    ? `${complaint.affected_quantity}${containerDetails ? ` (${containerDetails})` : ''}`
    : containerDetails

  return (
    <FormSection
      number="2"
      title="Product & batch identification"
      description="Product identity, traceability, and affected quantity."
      headingId="product-heading"
    >
      <RecordField
        field="product_name"
        label="Product name (API / FDF)"
        value={complaint.product_name}
        changed={includesAny(changedFields, 'product_name')}
      />
      <RecordField
        field="strength_or_grade"
        label="Product strength / grade"
        value={strengthOrGrade}
        changed={includesAny(changedFields, 'strength', 'pharmacopeial_grade')}
      />
      <RecordField
        field="batch_number"
        label="Batch / lot number"
        value={complaint.batch_number}
        changed={includesAny(changedFields, 'batch_number')}
      />
      <RecordField
        field="affected_quantity"
        label="Affected quantity"
        value={affectedQuantity}
        changed={includesAny(changedFields, 'affected_quantity', 'pack_details')}
      />
      <RecordField
        field="manufacturing_date"
        label="Manufacturing date"
        value={complaint.manufacturing_date}
        type="date"
        changed={includesAny(changedFields, 'manufacturing_date')}
      />
      <RecordField
        field="expiry_date"
        label="Expiry / retest date"
        value={complaint.expiry_date}
        type="date"
        changed={includesAny(changedFields, 'expiry_date')}
      />
    </FormSection>
  )
}

export function FacilityImpactSection({ complaint, changedFields }: SectionProps) {
  return (
    <FormSection
      number="3"
      title="Facility & material impact"
      description="Operational origin and any non-product material implicated."
      headingId="facility-heading"
    >
      <RecordField
        field="originating_site_block"
        label="Originating site block"
        value={complaint.originating_site_block}
        changed={includesAny(changedFields, 'originating_site_block')}
      />
      <RecordField
        field="impacted_non_product_materials"
        label="Impacted non-product materials (NPM)"
        value={complaint.impacted_non_product_materials}
        changed={includesAny(changedFields, 'impacted_non_product_materials')}
      />
    </FormSection>
  )
}

export function DefectAnalysisSection({ complaint, changedFields }: SectionProps) {
  return (
    <FormSection
      number="4"
      title="Defect analysis"
      description="Structured category and source-faithful complaint narrative."
      headingId="defect-heading"
    >
      <RecordField
        field="defect_category"
        label="Complaint category"
        value={complaint.defect_category}
        changed={includesAny(changedFields, 'defect_category')}
        wide
      />
      <RecordField
        field="complaint_description"
        label="Complaint description"
        value={complaint.complaint_description}
        type="textarea"
        changed={includesAny(changedFields, 'complaint_description')}
        wide
      />
    </FormSection>
  )
}

export function AdditionalIntakeDetails({ complaint, changedFields }: SectionProps) {
  return (
    <details className="additional-details">
      <summary>
        <span>
          <strong>Additional intake details</strong>
          <small>Contact, packaging, storage, exposure, and evidence</small>
        </span>
        <ChevronRight size={16} aria-hidden="true" />
      </summary>
      <div className="form-grid additional-details__grid">
        <RecordField
          field="received_date"
          label="Date received"
          value={complaint.received_date}
          type="date"
          changed={includesAny(changedFields, 'received_date')}
        />
        <RecordField
          field="country"
          label="Market / country"
          value={complaint.country}
          changed={includesAny(changedFields, 'country')}
        />
        <RecordField
          field="contact_name"
          label="Contact person"
          value={complaint.contact_name}
          changed={includesAny(changedFields, 'contact_name')}
        />
        <RecordField
          field="contact_email"
          label="Contact email"
          value={complaint.contact_email}
          changed={includesAny(changedFields, 'contact_email')}
        />
        <RecordField
          field="contact_phone"
          label="Contact phone"
          value={complaint.contact_phone}
          changed={includesAny(changedFields, 'contact_phone')}
        />
        <RecordField
          field="product_type"
          label="Product type"
          value={complaint.product_type}
          changed={includesAny(changedFields, 'product_type')}
        />
        <RecordField
          field="dosage_form"
          label="Dosage form"
          value={complaint.dosage_form}
          changed={includesAny(changedFields, 'dosage_form')}
        />
        <RecordField
          field="brand_name"
          label="Brand name"
          value={complaint.brand_name}
          changed={includesAny(changedFields, 'brand_name')}
        />
        <RecordField
          field="pack_details"
          label="Pack / container details"
          value={complaint.pack_details}
          changed={includesAny(changedFields, 'pack_details')}
        />
        <RecordField
          field="storage_conditions"
          label="Storage / transport conditions"
          value={complaint.storage_conditions}
          changed={includesAny(changedFields, 'storage_conditions')}
        />
        <RecordField
          field="discovery_date"
          label="Date discovered"
          value={complaint.discovery_date}
          type="date"
          changed={includesAny(changedFields, 'discovery_date')}
        />
        <RecordField
          field="discovery_location"
          label="Discovery location"
          value={complaint.discovery_location}
          changed={includesAny(changedFields, 'discovery_location')}
        />
        <RecordField
          field="sample_available"
          label="Sample available"
          value={complaint.sample_available}
          type="boolean"
          changed={includesAny(changedFields, 'sample_available')}
        />
        <RecordField
          field="photos_available"
          label="Photos available"
          value={complaint.photos_available}
          type="boolean"
          changed={includesAny(changedFields, 'photos_available')}
        />
        <RecordField
          field="patient_exposure"
          label="Patient / process exposure"
          value={complaint.patient_exposure}
          changed={includesAny(changedFields, 'patient_exposure')}
        />
        <RecordField
          field="adverse_event_reported"
          label="Adverse event reported"
          value={complaint.adverse_event_reported}
          type="boolean"
          changed={includesAny(changedFields, 'adverse_event_reported')}
        />
      </div>
    </details>
  )
}
