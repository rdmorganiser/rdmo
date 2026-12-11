import React from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import isNil from 'lodash/isNil'

const Dropdown = ({ label, items, autoClose = 'true' }) => (
  <div className="dropdown">
    <button
      type="button" className="btn btn-sm btn-light border dropdown-toggle"
      data-bs-toggle="dropdown" data-bs-auto-close={autoClose}
      data-bs-popper-config='{"strategy":"fixed"}' aria-expanded="false">
      {label}
    </button>
    <ul className="dropdown-menu">
      {
        items.map((item) => (
          <li key={item.label}>
            <button
              type="button" className="dropdown-item d-flex align-items-center gap-2"
              disabled={item.disabled} aria-pressed={isNil(item.active) ? undefined : item.active}
              onClick={item.onClick}>
              {
                !isNil(item.active) && (
                  <i className={classNames('bi', item.active ? 'bi-check-square' : 'bi-square')} aria-hidden="true" />
                )
              }
              {item.label}
            </button>
          </li>
        ))
      }
    </ul>
  </div>
)

Dropdown.propTypes = {
  label: PropTypes.string.isRequired,
  items: PropTypes.arrayOf(PropTypes.shape({
    label: PropTypes.string.isRequired,
    onClick: PropTypes.func.isRequired,
    active: PropTypes.bool,
    disabled: PropTypes.bool
  })).isRequired,
  autoClose: PropTypes.oneOf(['true', 'false', 'inside', 'outside'])
}

export default Dropdown
