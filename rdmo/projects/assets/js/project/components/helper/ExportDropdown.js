import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'
import { isEmpty, isNil } from 'lodash'

import { downloadExport } from '../../actions/exportActions'
import { navigateDashboard } from '../../actions/navigationActions'
import { selectProjectExports, selectSnapshotExports } from '../../selectors/transfer'

const ExportDropdown = ({ snapshotId = null, iconOnly = false }) => {
  const dispatch = useDispatch()

  // for a snapshot, only the exports which support snapshots are shown
  const exports = useSelector(isNil(snapshotId) ? selectProjectExports : selectSnapshotExports)

  const label = isNil(snapshotId) ? gettext('Export') : gettext('Export snapshot')

  const handleClick = (key, download) => {
    if (download) {
      dispatch(downloadExport(key, snapshotId))
    } else if (isNil(snapshotId)) {
      dispatch(navigateDashboard({ area: 'transfer', exportKey: key }))
    } else {
      dispatch(navigateDashboard({ area: 'snapshots', snapshotId, exportKey: key }))
    }
  }

  return !isEmpty(exports) && (
    <div className="dropdown">
      <button
        type="button"
        className={iconOnly ? 'link' : 'link text-nowrap dropdown-toggle'}
        data-bs-toggle="dropdown"
        data-bs-popper-config='{"strategy":"fixed"}'
        aria-expanded="false"
        aria-label={label}
        title={label}
      >
        {
          iconOnly ? <i className="bi bi-download" aria-hidden="true" /> : label
        }
      </button>

      <ul className="dropdown-menu dropdown-menu-end">
        {
          exports.map(([key, { label, download }]) => (
            <li key={key}>
              <button type="button" className="dropdown-item" onClick={() => handleClick(key, download)}>
                <i className={download ? 'bi bi-download me-2' : 'bi bi-arrow-right me-2'} aria-hidden="true"></i>
                {label}
              </button>
            </li>
          ))
        }
      </ul>
    </div>
  )
}

ExportDropdown.propTypes = {
  snapshotId: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
  iconOnly: PropTypes.bool
}

export default ExportDropdown
