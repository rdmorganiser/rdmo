import React from 'react'
import PropTypes from 'prop-types'
import isUndefined from 'lodash/isUndefined'
import uniqueId from 'lodash/uniqueId'

const Warnings = ({ elementWarnings }) => {
  // flatten the warnings, which are grouped by uri, and filter out duplicate warnings
  const warnings = isUndefined(elementWarnings) ? [] : [...new Set(Object.values(elementWarnings).flat())]

  return warnings.length > 0 && (
    <div className="alert alert-warning my-2" role="alert">
      <ul className="list-unstyled mb-0">
        {
          warnings.map(message => (
            <li key={uniqueId('warning-message')}>{message}</li>
          ))
        }
      </ul>
    </div>
  )
}

Warnings.propTypes = {
  elementWarnings: PropTypes.object
}

export default Warnings
