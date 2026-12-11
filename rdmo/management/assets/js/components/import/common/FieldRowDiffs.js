import React from 'react'
import PropTypes from 'prop-types'
import ReactDiffViewer from 'react-diff-viewer-continued'
import isEmpty from 'lodash/isEmpty'

import Errors from './Errors'
import Warnings from './Warnings'

// the colors are defined as css variables for .diff-viewer (see rdmo/core/assets/scss/base/diff.scss),
// so that they can be changed by a theme without rebuilding the frontend
const styles = {
  variables: {
    light: {
      diffViewerBackground: 'var(--rdmo-diff-bg)',
      addedBackground: 'var(--rdmo-diff-added-bg)',
      removedBackground: 'var(--rdmo-diff-removed-bg)',
      changedBackground: 'var(--rdmo-diff-bg)',
      gutterBackground: 'var(--rdmo-diff-bg)',
      wordAddedBackground: 'var(--rdmo-diff-word-added-bg)',
      wordRemovedBackground: 'var(--rdmo-diff-word-removed-bg)'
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

const FieldRowDiffs = ({ element, field }) => {
  if (isEmpty(element.updated_and_changed[field])) {
    return null
  }
  const fieldDiffData = element.updated_and_changed[field]
  const newVal = fieldDiffData.newValue ?? ''
  const oldVal = fieldDiffData.oldValue ?? ''
  const changed = fieldDiffData.changed ?? false
  const compareMethod = fieldDiffData.compareMethod
  const splitView = false
  const hideLineNumbers = true
  const warnings = fieldDiffData.warnings ?? {}
  const errors = fieldDiffData.errors ?? []

  return (changed && (
    <div className="diff-viewer">
      <ReactDiffViewer
        styles={styles}
        oldValue={oldVal}
        newValue={newVal}
        compareMethod={compareMethod}
        splitView={splitView}
        hideSummary={true}
        showDiffOnly={false}
        hideLineNumbers={hideLineNumbers}
      />
      {
        !isEmpty(warnings) && (
          <>
            <Warnings
              elementWarnings={fieldDiffData.warnings}
              elementModel={element.model} elementURI={element.uri}
              showTitle={true} shouldShowURI={false}/>
          </>
        )
      }
      {
        !isEmpty(errors) && (
          <>
            <Errors element={fieldDiffData} />
          </>
        )
      }
    </div>
  )
  )
}

FieldRowDiffs.propTypes = {
  element: PropTypes.object.isRequired,
  field: PropTypes.string.isRequired,
}

export default FieldRowDiffs
