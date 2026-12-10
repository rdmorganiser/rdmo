import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { isEmpty } from 'lodash'

import { downloadExport } from '../../../actions/exportActions'
import { navigateDashboard } from '../../../actions/navigationActions'
import { selectProjectExports } from '../../../selectors/transfer'

const ExportDropdown = () => {
  const dispatch = useDispatch()

  const projectExports = useSelector(selectProjectExports)

  const handleClick = (key, download) => {
    if (download) {
      dispatch(downloadExport(key))
    } else {
      dispatch(navigateDashboard({ area: 'transfer', exportKey: key }))
    }
  }

  return !isEmpty(projectExports) && (
    <div className="dropdown dropdown-menu-end">
      <button
        type="button"
        className="link text-nowrap dropdown-toggle"
        data-bs-toggle="dropdown"
        aria-expanded="false"
        title={gettext('Export')}
      >
        {gettext('Export')}
      </button>

      <ul className="dropdown-menu">
        {
          projectExports.map(([key, { label, download }]) => (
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

export default ExportDropdown
