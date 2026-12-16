import React from 'react'
import PropTypes from 'prop-types'
import {isUndefined} from 'lodash'

const renderElementLengthText = (label, length) => (
  length > 0 && (
    <span className="text-body-secondary">{label}: {length}</span>
  )
)

const scrollToTop = () => window.scrollTo({ top: 0, behavior: 'smooth' })

const renderStatusBadge = (label, className) => (
  <span
    role="button" tabIndex={0}
    className={`badge rounded-pill cursor-pointer ${className}`}
    onClick={scrollToTop}
    onKeyDown={(event) => (event.key === 'Enter' || event.key === ' ') && scrollToTop()}>
    {label}
  </span>
)

const renderStatus = (warningsLength, errorsLength, success) => {
  if (errorsLength > 0) {
    return renderStatusBadge(gettext('Errors'), 'text-bg-danger')
  } else if (warningsLength > 0) {
    return renderStatusBadge(gettext('Warnings'), 'text-bg-warning')
  } else if (success) {
    return renderStatusBadge(gettext('Success'), 'text-bg-success')
  } else {
    return null
  }
}

const ImportInfo = ({
  elementsLength,
  updatedLength,
  createdLength,
  changedLength,
  warningsLength,
  errorsLength,
  shownLength,
  success = false
}) => {
  if (isUndefined(elementsLength) || elementsLength === 0) {
    return null
  }

  return (
    <div className="d-flex flex-wrap align-items-center gap-2">
      {renderElementLengthText(gettext('Total'), elementsLength)}
      {renderElementLengthText(gettext('Updated'), updatedLength)}
      {renderElementLengthText(gettext('Changed'), changedLength)}
      {renderElementLengthText(gettext('Created'), createdLength)}
      <span className="text-body-secondary">
        {gettext('Shown')}: {shownLength} / {elementsLength}
      </span>
      {renderStatus(warningsLength, errorsLength, success)}
    </div>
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
  success: PropTypes.bool,
}

export default ImportInfo
