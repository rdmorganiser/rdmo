import React from 'react'
import PropTypes from 'prop-types'
import isEmpty from 'lodash/isEmpty'

const Success = ({ elements, success }) => {
  // an element counts as imported if it was created or updated, even if it has errors afterwards
  // (e.g. if it could not be added to its parent element)
  const importedLength = elements.filter(element => element.created || element.updated).length
  const hasErrors = elements.some(element => !isEmpty(element.errors))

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
