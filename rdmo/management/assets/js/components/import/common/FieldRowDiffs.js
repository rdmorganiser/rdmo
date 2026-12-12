import React from 'react'
import PropTypes from 'prop-types'
import isEmpty from 'lodash/isEmpty'

import DiffViewer from 'rdmo/core/assets/js/components/DiffViewer'

import Errors from './Errors'
import Warnings from './Warnings'

const FieldRowDiffs = ({ element, field }) => {
  if (isEmpty(element.updated_and_changed[field])) {
    return null
  }
  const fieldDiffData = element.updated_and_changed[field]
  const newVal = fieldDiffData.newValue ?? ''
  const oldVal = fieldDiffData.oldValue ?? ''
  const changed = fieldDiffData.changed ?? false
  const compareMethod = fieldDiffData.compareMethod
  const warnings = fieldDiffData.warnings ?? {}
  const errors = fieldDiffData.errors ?? []

  return (changed && (
    <div>
      <DiffViewer oldValue={oldVal} newValue={newVal} compareMethod={compareMethod} />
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
