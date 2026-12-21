import React from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'

const DiffValue = ({ value = '', type = null, className }) => (
  <div className={classNames('diff-viewer', className)}>
    <div className={classNames('diff-value', { [`diff-value-${type}`]: type })}>
      {
        value.split('\n').map((line, index) => (
          <div key={index} className="diff-value-line">{line}</div>
        ))
      }
    </div>
  </div>
)

DiffValue.propTypes = {
  value: PropTypes.string,
  type: PropTypes.oneOf(['unchanged', 'added', 'removed']),
  className: PropTypes.string
}

export default DiffValue
