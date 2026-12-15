import React from 'react'
import PropTypes from 'prop-types'
import isEmpty from 'lodash/isEmpty'

const Success = ({ elements, success }) => {
  const importedLength = elements.filter(element => isEmpty(element.errors)).length
  const hasErrors = importedLength < elements.length

  const importedMessage = interpolate(ngettext(
    'One element was imported.', '%s elements were imported.', importedLength
  ), [importedLength])

  if (!success) {
    return null
  }

  return hasErrors ? (
    <div className="alert alert-warning mb-0" role="alert">
      {gettext('The import was completed with errors.')} {importedMessage}
    </div>
  ) : (
    <div className="alert alert-success mb-0" role="alert">
      {gettext('The import was successful.')} {importedMessage}
    </div>
  )
}

Success.propTypes = {
  elements: PropTypes.array.isRequired,
  success: PropTypes.bool.isRequired
}

export default Success
