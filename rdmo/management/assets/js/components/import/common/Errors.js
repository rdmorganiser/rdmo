import React from 'react'
import PropTypes from 'prop-types'
import isUndefined from 'lodash/isUndefined'
import uniqueId from 'lodash/uniqueId'

const Errors = ({ elementErrors }) => {
  // filter out duplicate errors
  const errors = isUndefined(elementErrors) ? [] : [...new Set(elementErrors)]

  return errors.length > 0 && (
    <div className="alert alert-danger my-2" role="alert">
      <ul className="list-unstyled mb-0">
        {
          errors.map(message => (
            <li key={uniqueId('error-message')}>{message}</li>
          ))
        }
      </ul>
    </div>
  )
}

Errors.propTypes = {
  elementErrors: PropTypes.array
}

export default Errors
