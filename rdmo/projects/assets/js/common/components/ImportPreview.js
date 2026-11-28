import React, { useRef } from 'react'
import PropTypes from 'prop-types'
import { useSelector } from 'react-redux'
import { isEmpty, isNil } from 'lodash'

import { isChanged, isImportable } from '../utils/import'

import ImportField from './ImportField'

// the label of a value is the text of its question, values for the attribute id contain the title of a set,
// otherwise, the attribute is available in this instance, but there is no question for it in this catalog
const getValueLabel = (value) => {
  if (value.question) {
    return value.question.text
  } else if (value.attribute?.key === 'id') {
    return <i>{gettext('Title of a set.')}</i>
  } else {
    return (
      <span className="d-flex align-items-center gap-2">
        <i className="bi bi-ban" />
        <i>{gettext('Not available in this catalog.')}</i>
      </span>
    )
  }
}

const ImportPreview = ({ project, onSubmit, onCancel }) => {
  const formRef = useRef(null)

  // the buttons are disabled while the import is submitted, so that it is not submitted twice
  const isSubmitting = useSelector((state) => state.pending.items.includes('submitImport'))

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

    // the form data contains the ids of all checked fields as "fields"
    onSubmit(new FormData(event.target))
  }

  return (
    <form ref={formRef} className="import-preview card card-tile mb-5" onSubmit={handleSubmit}>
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
          <button type="button" className="btn btn-sm btn-light" onClick={onCancel} disabled={isSubmitting}>
            {gettext('Cancel')}
          </button>
          <button type="submit" className="btn btn-sm btn-primary" disabled={isSubmitting}>
            {gettext('Import')}
          </button>
        </div>
      </div>

      <div className="card-body">
        <div className="d-flex flex-column gap-3">
          <h2 className="mb-0">{gettext('Project')}</h2>
          <ImportField
            id="title"
            label={gettext('Title')}
            currentValue={project.current?.title}
            importedValue={project.title}
          />
          <ImportField
            id="description"
            label={gettext('Description')}
            currentValue={project.current?.description}
            importedValue={project.description}
          />
          {
            !isNil(project.catalog) && (
              <ImportField
                id="catalog"
                label={gettext('Catalog')}
                currentValue={project.current?.catalog?.title}
                importedValue={project.catalog.title}
              />
            )
          }
        </div>
      </div>

      <div className="card-body border-top">
        <div className="d-flex flex-column gap-3">
          <h2 className="mb-0">{gettext('Values')}</h2>
          {
            isEmpty(project.values.filter(isImportable)) ? (
              <p className="text-muted">{gettext('There are no values.')}</p>
            ) : (
              // the index of the value in the full list is used for the id, to be found on the server
              project.values.map((value, index) => isImportable(value) && (
                <ImportField
                  key={index}
                  id={`values.${index}`}
                  label={getValueLabel(value)}
                  currentValue={value.current?.value_and_unit}
                  importedValue={value.value_and_unit} />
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
              />
              <ImportField
                id={`snapshots.${snapshotIndex}.description`}
                label={gettext('Description')}
                currentValue={snapshot.current?.description}
                importedValue={snapshot.description}
              />
              <h3 className="mb-0">{gettext('Values')}</h3>
              {
                isEmpty(snapshot.values.filter(
                  value => (
                    isImportable(isChanged) && isChanged(value.current?.value_and_unit, value.value_and_unit)
                  )
                )) ? (
                    <p className="text-muted mb-0">{gettext('There are no values.')}</p>
                  ) : (
                    snapshot.values.map((value, index) => isImportable(value) && (
                      <ImportField
                        key={index}
                        id={`snapshots.${snapshotIndex}.values.${index}`}
                        label={getValueLabel(value)}
                        currentValue={value.current?.value_and_unit}
                        importedValue={value.value_and_unit}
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
  onSubmit: PropTypes.func.isRequired,
  onCancel: PropTypes.func.isRequired
}

export default ImportPreview
