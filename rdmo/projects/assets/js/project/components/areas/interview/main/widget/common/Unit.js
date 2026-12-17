import React from 'react'
import PropTypes from 'prop-types'
import { isEmpty } from 'lodash'

const Unit = ({ unit }) => {
  return !isEmpty(unit) && (
    <div className="unit">
      <span className="unit-string" title={gettext('The unit for this answer.')}>{unit}</span>
    </div>
  )
}

Unit.propTypes = {
  unit: PropTypes.string
}

export default Unit
