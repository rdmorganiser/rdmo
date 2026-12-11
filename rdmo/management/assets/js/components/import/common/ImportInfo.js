import React from 'react'
import PropTypes from 'prop-types'
import {isUndefined} from 'lodash'

const renderElementLengthInfo = (label, length, className = 'text-bg-light border') => (
  length > 0 && (
    <span className={`badge rounded-pill ${className}`}>{gettext(label)}: {length}</span>
  )
)

const ImportInfo = ({
  elementsLength,
  updatedLength,
  createdLength,
  changedLength,
  warningsLength,
  errorsLength,
  shownLength
}) => {
  if (isUndefined(elementsLength) || elementsLength === 0) {
    return null
  }

  return (
    <>
      {renderElementLengthInfo('Total', elementsLength)}
      {renderElementLengthInfo('Updated', updatedLength)}
      {renderElementLengthInfo('Changed', changedLength)}
      {renderElementLengthInfo('Created', createdLength)}
      {renderElementLengthInfo('Warnings', warningsLength, 'text-bg-warning')}
      {renderElementLengthInfo('Errors', errorsLength, 'text-bg-danger')}
      <span className="badge rounded-pill text-bg-light border">
        {gettext('Shown')}: {shownLength} / {elementsLength}
      </span>
    </>
  )
}

ImportInfo.propTypes = {
  elementsLength: PropTypes.number,
  updatedLength: PropTypes.number,
  createdLength: PropTypes.number,
  changedLength: PropTypes.number,
  warningsLength: PropTypes.number,
  errorsLength: PropTypes.number,
  shownLength: PropTypes.number,
}

export default ImportInfo
