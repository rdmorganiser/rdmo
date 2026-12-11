import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch } from 'react-redux'

const ImportDropdown = ({ label, items }) => {
  const dispatch = useDispatch()

  return (
    <div className="dropdown">
      <button
        type="button" className="btn btn-sm btn-light border dropdown-toggle"
        data-bs-toggle="dropdown" data-bs-popper-config='{"strategy":"fixed"}' aria-expanded="false">
        {label}
      </button>
      <ul className="dropdown-menu">
        {
          items.map(([enabled, itemLabel, action, value]) => (
            <li key={itemLabel}>
              <button
                type="button" className="dropdown-item" disabled={!enabled}
                onClick={() => dispatch(action(value))}>
                {itemLabel}
              </button>
            </li>
          ))
        }
      </ul>
    </div>
  )
}

ImportDropdown.propTypes = {
  label: PropTypes.string.isRequired,
  items: PropTypes.array.isRequired
}

export default ImportDropdown
