import React from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import uniqueId from 'lodash/uniqueId'

import { useConfigToggle } from 'rdmo/core/assets/js/hooks'

const ErrorsAggregated = ({ elements }) => {
  const [showErrors, toggleShowErrors] = useConfigToggle('filter.import.errors.show')

  // aggregate all errors into a single flat array and filter out duplicate errors
  const errors = [...new Set(elements.flatMap(element => element.errors))]

  return errors.length > 0 && (
    <div className="alert alert-danger mb-0" role="alert">
      <div className="d-flex align-items-center cursor-pointer" onClick={toggleShowErrors}>
        <div className="flex-grow-1">
          <strong>
            {interpolate(ngettext('One error occurred.', '%s errors occurred.', elements.length), [elements.length])}
          </strong>
        </div>
        <span className={classNames('bi', {'bi-chevron-down': !showErrors, 'bi-chevron-up': showErrors})}></span>
      </div>
      {
        showErrors && (
          <ul className="mt-2 mb-0">
            {
              errors.map(message => (
                <li key={uniqueId('error-message')}>{message}</li>
              ))
            }
          </ul>
        )
      }
    </div>
  )
}

ErrorsAggregated.propTypes = {
  elements: PropTypes.array.isRequired
}

export default ErrorsAggregated
