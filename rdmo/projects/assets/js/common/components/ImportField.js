import React from 'react'
import PropTypes from 'prop-types'

import DiffValue from 'rdmo/core/assets/js/components/DiffValue'
import DiffViewer from 'rdmo/core/assets/js/components/DiffViewer'

import { showField } from '../utils/transfer'

const ImportField = ({
  id, label, currentValue, importedValue, changed, warnings = [], errors = [], showUnchanged = true
}) => {
  // unchanged fields can be hidden, unless there are warnings or errors for them
  if (!showField(showUnchanged, changed, warnings, errors)) {
    return null
  }

  const currentString = String(currentValue ?? '')
  const importedString = String(importedValue ?? '')

  const renderValue = () => {
    if (currentString === importedString) {
      return <DiffValue value={importedString} type="unchanged" />
    } else if (currentString === '') {
      return <DiffValue value={importedString} type="added" />
    } else if (importedString === '') {
      return <DiffValue value={currentString} type="removed" />
    } else {
      return <DiffViewer oldValue={currentString} newValue={importedString} />
    }
  }

  // the id of the field is sent to the server, if the checkbox is checked
  const inputId = `import-field-${id}`

  return (
    <div className="d-flex align-items-start gap-2">
      <input
        className="form-check-input flex-shrink-0 mt-1"
        type="checkbox"
        name="fields"
        value={id}
        id={inputId}
        disabled={!changed}
        defaultChecked={changed}
      />
      <div className="flex-grow-1">
        <label className="form-check-label" htmlFor={inputId}>{label}</label>
        <div className="mt-1">{renderValue()}</div>
        {
          warnings.map((warning, index) => (
            <div key={index} className="form-text text-warning-emphasis">{warning}</div>
          ))
        }
        {
          errors.map((error, index) => (
            <div key={index} className="invalid-feedback d-block">{error}</div>
          ))
        }
      </div>
    </div>
  )
}

ImportField.propTypes = {
  id: PropTypes.string.isRequired,
  label: PropTypes.node.isRequired,
  currentValue: PropTypes.any,
  importedValue: PropTypes.any,
  changed: PropTypes.bool.isRequired,
  warnings: PropTypes.array,
  errors: PropTypes.array,
  showUnchanged: PropTypes.bool
}

export default ImportField
