import React from 'react'
import PropTypes from 'prop-types'
import ReactDiffViewer, { DiffMethod } from 'react-diff-viewer-continued'
import { isEmpty } from 'lodash'

import { isChanged } from '../utils/import'

const styles = {
  variables: {
    light: {
      diffViewerBackground: '#fff',
      addedBackground: '#eafaf0',
      removedBackground: '#fff0f2',
      changedBackground: '#fff',
      gutterBackground: '#fff',
      wordAddedBackground: '#a7e8b8',
      wordRemovedBackground: '#f5b5bf'
    }
  },
  diffContainer: {
    minWidth: '100%',
    maxWidth: '100%',
    width: '100%'
  },
  contentText: {
    lineHeight: '1.6em',
    overflowWrap: 'anywhere',
    wordBreak: 'break-word'
  }
}

const ImportField = ({ id, label, currentValue, importedValue, warnings = [], errors = [] }) => {
  // if nothing changes, nothing is shown, unless there are warnings or errors for this field
  if (!isChanged(currentValue, importedValue) && isEmpty(warnings) && isEmpty(errors)) {
    return null
  }

  const currentString = String(currentValue ?? '')
  const importedString = String(importedValue ?? '')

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
        defaultChecked
      />
      <div className="flex-grow-1">
        <label className="form-check-label" htmlFor={inputId}>{label}</label>
        <div className="mt-1">
          {/* without a current value (e.g. for a new project), the imported value is shown as added */}
          <ReactDiffViewer
            styles={styles}
            oldValue={currentString}
            newValue={importedString}
            compareMethod={DiffMethod.CHARS}
            splitView={false}
            hideLineNumbers={true}
            hideSummary={true}
            disableWorker={true}
          />
        </div>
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
  warnings: PropTypes.array,
  errors: PropTypes.array
}

export default ImportField
