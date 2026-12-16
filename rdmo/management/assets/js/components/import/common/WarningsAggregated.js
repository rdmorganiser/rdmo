import React from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import uniqueId from 'lodash/uniqueId'

import { useConfigToggle } from 'rdmo/core/assets/js/hooks'

const WarningsAggregated = ({ elements }) => {
  const [showWarnings, toggleShowWarnings] = useConfigToggle('filter.import.warnings.show')

  // aggregate all warnings into a single flat array and filter out duplicate warnings
  const warnings = [...new Set(elements.flatMap(element => Object.values(element.warnings).flat()))]

  const warningsText = interpolate(
    ngettext('One warning occurred.', '%s warnings occurred.', warnings.length), [warnings.length]
  )

  return warnings.length > 0 && (
    <div className="alert alert-warning mb-0" role="alert">
      <div className="d-flex align-items-center cursor-pointer" onClick={toggleShowWarnings}>
        <div className="flex-grow-1">
          <strong>{warningsText}</strong>
        </div>
        <span className={classNames('bi', {'bi-chevron-down': !showWarnings, 'bi-chevron-up': showWarnings})}></span>
      </div>
      {
        showWarnings && (
          <ul className="mt-2 mb-0">
            {
              warnings.map(message => (
                <li key={uniqueId('warning-message')}>{message}</li>
              ))
            }
          </ul>
        )
      }
    </div>
  )
}

WarningsAggregated.propTypes = {
  elements: PropTypes.array.isRequired
}

export default WarningsAggregated
