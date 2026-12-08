import React, { useRef } from 'react'
import PropTypes from 'prop-types'
import { useSelector } from 'react-redux'
import { isEmpty } from 'lodash'

import { getMessages, isImportable, showProject, showValue } from '../utils/import'

import ImportField from './ImportField'

// the label of a value is the text of its question, values for the attribute id contain the title of a set,
// otherwise, the attribute is available in this instance, but there is no question for it in this catalog
const getValueLabel = (value) => {
  if (value.question) {
    return value.question.text
  } else if (value.attribute?.key === 'id') {
    return <i>{gettext('The title for this set.')}</i>
  } else {
    return (
      <span className="d-flex align-items-center gap-2">
        <i className="bi bi-ban" />
        <i>{gettext('Not available in this catalog.')}</i>
      </span>
    )
  }
}

const ImportPreview = ({ project, onSubmit }) => {
  const formRef = useRef(null)

  // the buttons are disabled while the import is submitted, so that it is not submitted twice
  const isSubmitting = useSelector((state) => state.pending.items.includes('submitImport'))

  // the warnings and errors which do not belong to a field, e.g. for the file quota
  const nonFieldWarnings = project.warnings?.non_field_warnings ?? []
  const nonFieldErrors = project.errors?.non_field_errors ?? []

  // the checkboxes are not controlled, so they are set directly in the form
  const setAllChecked = (checked) => {
    formRef.current.querySelectorAll('input[name="fields"]').forEach((input) => {
      input.checked = checked
    })
  }

  const handleSubmit = (event) => {
    event.preventDefault()

    // e.g. submitting with the enter key, while the import is already submitted
    if (isSubmitting) {
      return
    }

    // the form data contains the ids of all checked fields as "fields", and the submitter adds
    // the name of the clicked button, i.e. cancel, so that the plugin can clean up
    onSubmit(new FormData(event.target, event.nativeEvent.submitter))
  }

  return (
    <form ref={formRef} className="import-preview card card-tile mb-5" onSubmit={handleSubmit}>
      {
        // the token identifies the imported file, so that the preview cannot be submitted for a different file
        project.token && <input type="hidden" name="token" value={project.token} />
      }
      <div className="card-header sticky-top d-flex align-items-center justify-content-between gap-2">
        <strong>
          {project.file_name ? interpolate(gettext('Import from %s'), [project.file_name]) : gettext('Import')}
        </strong>
        <div className="d-flex align-items-center gap-2">
          <button
            type="button"
            className="btn btn-sm btn-light"
            onClick={() => setAllChecked(true)}
            disabled={isSubmitting}
          >
            {gettext('Select all')}
          </button>
          <button
            type="button"
            className="btn btn-sm btn-light"
            onClick={() => setAllChecked(false)}
            disabled={isSubmitting}
          >
            {gettext('Deselect all')}
          </button>
          <button type="submit" name="cancel" className="btn btn-sm btn-light" disabled={isSubmitting}>
            {gettext('Cancel')}
          </button>
          <button type="submit" className="btn btn-sm btn-primary" disabled={isSubmitting}>
            {gettext('Import')}
          </button>
        </div>
      </div>

      {
        !(isEmpty(nonFieldWarnings) && isEmpty(nonFieldErrors)) && (
          <div className="card-body border-bottom d-flex flex-column gap-2">
            {
              nonFieldWarnings.map((warning, index) => (
                <div key={`warning-${index}`} className="alert alert-warning mb-0">{warning}</div>
              ))
            }
            {
              nonFieldErrors.map((error, index) => (
                <div key={`error-${index}`} className="alert alert-danger mb-0">{error}</div>
              ))
            }
          </div>
        )
      }

      <div className="card-body">
        <div className="d-flex flex-column gap-3">
          <h2 className="mb-0">{gettext('Project')}</h2>
          {
            showProject(project) ? (
              <>
                <ImportField
                  id="title"
                  label={gettext('Title')}
                  currentValue={project.current?.title}
                  importedValue={project.title}
                  changed={project.changed?.title}
                  warnings={project.warnings?.title}
                  errors={project.errors?.title}
                />
                <ImportField
                  id="description"
                  label={gettext('Description')}
                  currentValue={project.current?.description}
                  importedValue={project.description}
                  changed={project.changed?.description}
                  warnings={project.warnings?.description}
                  errors={project.errors?.description}
                />
                <ImportField
                  id="catalog"
                  label={gettext('Catalog')}
                  currentValue={project.current?.catalog?.title}
                  importedValue={project.catalog?.title}
                  changed={project.changed?.catalog}
                  warnings={project.warnings?.catalog}
                  errors={project.errors?.catalog}
                />
              </>
            ) : (
              <p className="help-text mb-0">{gettext('There is no project information to import.')}</p>
            )
          }
        </div>
      </div>

      <div className="card-body border-top">
        <div className="d-flex flex-column gap-3">
          <h2 className="mb-0">{gettext('Values')}</h2>
          {
            isEmpty(project.values.filter(showValue)) ? (
              <p className="help-text mb-0">{gettext('There are no values to import.')}</p>
            ) : (
              // the index of the value in the full list is used for the id, to be found on the server
              project.values.map((value, index) => isImportable(value) && (
                <ImportField
                  key={index}
                  id={`values.${index}`}
                  label={getValueLabel(value)}
                  currentValue={value.current?.value_display}
                  importedValue={value.value_display}
                  changed={value.changed}
                  warnings={getMessages(value.warnings)}
                  errors={getMessages(value.errors)}
                />
              ))
            )
          }
        </div>
      </div>

      {
        (project.snapshots ?? []).map((snapshot, snapshotIndex) => (
          <div key={snapshotIndex} className="card-body border-top">
            <div className="d-flex flex-column gap-3">
              <h2 className="mb-0">{interpolate(gettext('Snapshot %s'), [snapshotIndex + 1])}</h2>
              <ImportField
                id={`snapshots.${snapshotIndex}.title`}
                label={gettext('Title')}
                currentValue={snapshot.current?.title}
                importedValue={snapshot.title}
                changed={snapshot.changed?.title}
                warnings={snapshot.warnings?.title}
                errors={snapshot.errors?.title}
              />
              <ImportField
                id={`snapshots.${snapshotIndex}.description`}
                label={gettext('Description')}
                currentValue={snapshot.current?.description}
                importedValue={snapshot.description}
                changed={snapshot.changed?.description}
                warnings={snapshot.warnings?.description}
                errors={snapshot.errors?.description}
              />
              <h3 className="mb-0">{gettext('Values')}</h3>
              {
                isEmpty(snapshot.values.filter(showValue)) ? (
                  <p className="help-text mb-0">{gettext('There are no values to import.')}</p>
                ) : (
                  snapshot.values.map((value, index) => isImportable(value) && (
                    <ImportField
                      key={index}
                      id={`snapshots.${snapshotIndex}.values.${index}`}
                      label={getValueLabel(value)}
                      currentValue={value.current?.value_display}
                      importedValue={value.value_display}
                      changed={value.changed}
                      warnings={getMessages(value.warnings)}
                      errors={getMessages(value.errors)}
                    />
                  ))
                )
              }
            </div>
          </div>
        ))
      }
    </form>
  )
}

ImportPreview.propTypes = {
  project: PropTypes.object.isRequired,
  onSubmit: PropTypes.func.isRequired
}

export default ImportPreview
