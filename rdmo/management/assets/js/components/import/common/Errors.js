import React from 'react'
import PropTypes from 'prop-types'
import isUndefined from 'lodash/isUndefined'
import uniqueId from 'lodash/uniqueId'

const Errors = ({ elementErrors }) => {
  const show = !isUndefined(elementErrors) && elementErrors.length > 0

  // filter out duplicate errors
  const uniqueErrors = [...new Set(elementErrors)]

  return show && (
    <ul className="list-unstyled text-danger mb-0">
      {
        uniqueErrors.map(message => (
          <li key={uniqueId('error-message')}>{message}</li>
        ))
      }
    </ul>
  )
}

Errors.propTypes = {
  elementErrors: PropTypes.array.isRequired,
}

export default Errors
