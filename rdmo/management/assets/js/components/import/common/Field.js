import React from 'react'
import PropTypes from 'prop-types'

import FieldRowDiffs from './FieldRowDiffs'
import FieldRowValue from './FieldRowValue'

const FieldRow = ({ element, keyName, value }) => {
  const fieldDiffData = element.updated_and_changed?.[keyName]
  const showDiff = element.updated && element.changed && fieldDiffData?.changed

  return (
    <div className="mb-2">
      <div className="form-label fw-bold">
        <small>{keyName}</small>
      </div>
      <div className="form-control bg-body-tertiary p-0 overflow-hidden">
        {
          showDiff ? (
            <FieldRowDiffs element={element} field={keyName} />
          ) : (
            <FieldRowValue value={value} />
          )
        }
      </div>
    </div>
  )
}

FieldRow.propTypes = {
  element: PropTypes.object.isRequired,
  keyName: PropTypes.string.isRequired,
  value: PropTypes.any.isRequired,
}

export default FieldRow
