import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import classNames from 'classnames'

import { Link } from 'rdmo/core/assets/js/components'
import { baseUrl } from 'rdmo/core/assets/js/utils/meta'

import { navigateDashboard } from '../actions/navigationActions'
import { areaLabels } from '../constants/areas'
import { selectProjectExports, selectUpdateImports } from '../selectors/transfer'
import { buildPath } from '../utils/location'

const Sidebar = () => {
  const dispatch = useDispatch()

  const { area } = useSelector((state) => state.location)
  const { project, visibility } = useSelector((state) => state.project)
  const providers = useSelector((state) => state.integration.providers) ?? {}
  const hasExports = useSelector(selectProjectExports).length > 0
  const hasImports = useSelector(selectUpdateImports).length > 0

  const transferName = (hasExports && hasImports) ? gettext('Export / Import') : (
    hasExports ? gettext('Export') : gettext('Import')
  )

  const isShown = (item) => {
    switch (item.area) {
      case 'transfer':
        return hasExports || hasImports
      case 'integrations':
        return Object.keys(providers).length > 0
      default:
        return true
    }
  }

  const menuItems = [
    {
      title: '',
      items: [
        { area: 'dashboard', label: gettext('Dashboard'), icon: 'bi-grid' }
      ],
    },
    {
      title: gettext('Data management plan'),
      items: [
        { area: 'interview', label: areaLabels.interview, icon: 'bi-clipboard-check' },
        { area: 'documents', label: areaLabels.documents, icon: 'bi-file-text' },
        { area: 'snapshots', label: areaLabels.snapshots, icon: 'bi-stack' },
      ],
    },
    {
      title: gettext('Settings'),
      items: [
        { area: 'information', label: areaLabels.information, icon: 'bi-info-square' },
        { area: 'memberships', label: areaLabels.memberships, icon: 'bi-people' },
        { area: 'transfer', label: transferName, icon: 'bi-arrow-down-up' },
        { area: 'integrations', label: areaLabels.integrations, icon: 'bi-wrench'},
      ],
    },
  ]

  return project && (
    <div className="d-flex flex-column h-100">
      <div className="d-none d-lg-block card w-100 mb-3">
        <div className="card-body py-2">
          <h2 className="font-large mb-2">{project.title}</h2>
          <p className="font-normal text-muted m-0">{project.catalog_title}</p>
          {
            visibility?.help_display && (
              <p className="font-normal text-muted m-0 mt-2">{visibility?.help_display}</p>
            )
          }
        </div>
      </div>

      <div className="flex-lg-grow-1">
        {
          menuItems.map((group, groupIndex) => (
            <div key={groupIndex}>
              {
                group.title && <h3 className="d-none d-lg-block font-normal px-3 my-3">{group.title}</h3>
              }

              <nav className="nav nav-pills nav-fill flex-column">
                {
                  group.items.map((item, itemIndex) => (
                    isShown(item) && (
                      <Link
                        key={itemIndex}
                        href={buildPath({ area: item.area })}
                        title={item.label}
                        className={classNames('nav-link', { active: area === item.area })}
                        onClick={() => dispatch(navigateDashboard({ area: item.area }))}
                      >
                        <div className="d-flex align-items-center gap-2">
                          <i className={`bi ${item.icon}`}></i>
                          <span className="d-none d-lg-inline">{item.label}</span>
                        </div>
                      </Link>
                    )
                  ))
                }
              </nav>
            </div>
          ))
        }
      </div>

      <hr />

      <div className="text-center text-lg-start ms-lg-2">
        <a href={`${baseUrl}/projects/`}>
          <i className="bi bi-arrow-left"></i>
          <span className="d-none d-lg-inline ms-2">
            {gettext('Back to projects overview')}
          </span>
        </a>
      </div>
    </div>
  )
}

export default Sidebar
