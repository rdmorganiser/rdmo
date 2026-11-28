import React from 'react'
import PropTypes from 'prop-types'
import ReactDiffViewer, { DiffMethod } from 'react-diff-viewer-continued'
import { isNil } from 'lodash'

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

const ImportField = ({ id, label, currentValue, importedValue }) => {
  const importedString = String(importedValue ?? '')

  // empty values are not shown
  if (importedString === '') {
    return null
  }

  // if nothing changes, nothing is shown
  const currentString = isNil(currentValue) ? null : String(currentValue)
  if (currentString === importedString) {
    return null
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
        defaultChecked
      />
      <div className="flex-grow-1">
        <label className="form-check-label" htmlFor={inputId}>{label}</label>
        <div className="mt-1">
          {/* without a current value (e.g. for a new project), the imported value is shown as added */}
          <ReactDiffViewer
            styles={styles}
            oldValue={currentString ?? ''}
            newValue={importedString}
            compareMethod={DiffMethod.CHARS}
            splitView={false}
            hideLineNumbers={true}
            hideSummary={true}
            disableWorker={true}
          />
        </div>
      </div>
    </div>
  )
}

ImportField.propTypes = {
  id: PropTypes.string.isRequired,
  label: PropTypes.node.isRequired,
  currentValue: PropTypes.any,
  importedValue: PropTypes.any
}

export default ImportField
