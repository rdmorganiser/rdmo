import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import classNames from 'classnames'
import { isEmpty } from 'lodash'

import { Html, LinkButton, Tooltip } from 'rdmo/core/assets/js/components'
import { useModal } from 'rdmo/core/assets/js/hooks'

import { clearUploadError, uploadImport } from '../../../actions/importActions'
import { navigateDashboard } from '../../../actions/navigationActions'
import { selectParentImport, selectUploadImports } from '../../../selectors/transfer'
import { ExportDropdown, LocationLink } from '../../helper'

import UploadModal from '../../../../common/components/UploadModal'

const QuestionnaireOverview = () => {
  const dispatch = useDispatch()
  const templates = useSelector((state) => state.templates)
  const navigation = useSelector((state) => state.progress.navigation)
  const catalogHelp = useSelector((state) => state.project.project.catalog_help)
  const continuation = useSelector((state) => state.questionnaire.continuation)
  const parentImport = useSelector(selectParentImport)
  const uploadImports = useSelector(selectUploadImports)
  const uploadError = useSelector((state) => state.import.uploadError)

  const uploadModal = useModal()

  const handleOpenUpload = () => {
    dispatch(clearUploadError())
    uploadModal.open()
  }

  // after the upload, the import is shown in the transfer area, like when using the transfer area
  const handleUpload = (file) => {
    dispatch(uploadImport(file)).then((response) => {
      if (response?.location) {
        uploadModal.close()
        dispatch(navigateDashboard(response.location))
      } else if (response?.key) {
        uploadModal.close()
        dispatch(navigateDashboard({ area: 'transfer', importKey: response.key }))
      }
    })
  }

  const handleCardClick = (section) => dispatch(navigateDashboard({area: 'questionnaire', pageId: section.first}))

  return navigation && (
    <div className="project-questionnaire-overview">
      <div className="d-lg-flex justify-content-between align-items-center gap-5 mb-5">
        <h1 className="mb-lg-0 flex-grow-1">{gettext('Questionnaire')}</h1>

        {
          parentImport && (
            <LinkButton
              title={gettext('Import from parent project')}
              className="d-block"
              onClick={() => dispatch(navigateDashboard({ area: 'transfer', importKey: 'parent' }))}
            >
              <i className="bi bi-upload me-1"></i> {gettext('Import from parent project')}
            </LinkButton>
          )
        }
        {
          !isEmpty(uploadImports) && (
            <LinkButton
              title={gettext('Import from uploaded file')}
              className="d-block"
              onClick={handleOpenUpload}
            >
              <i className="bi bi-upload me-1"></i> {gettext('Import from uploaded file')}
            </LinkButton>
          )
        }
        <ExportDropdown />
      </div>

      {
        catalogHelp && (
          <div className="text-muted mb-4">
            <Html html={catalogHelp} />
          </div>
        )
      }

      {
        navigation.map((section, sectionIndex) => (
          <div key={section.id} className="d-flex align-items-center gap-4 mb-4">
            <div className="d-none d-md-block">
              {
                (isEmpty(section.pages) || section.count < section.total) ? (
                  <div className="circle border border-secondary text-secondary bg-white">
                    {sectionIndex + 1}
                  </div>
                ) : (
                  <div className="circle bg-primary text-white font-large">
                    <i className="bi bi-check-lg"></i>
                  </div>
                )
              }
            </div>

            <div
              className={
                classNames('card card-tile card-tile-border flex-grow-1', {
                  'cursor-pointer': !isEmpty(section.pages)
                })
              }
              onClick={isEmpty(section.pages) ? undefined : () => handleCardClick(section)}
            >
              <div className="card-body d-flex flex-column">
                <div className="row">
                  <div className="col-md-8 ps-5">
                    <h3 className="mb-2">
                      <Html html={section.title} />
                    </h3>
                    {
                      isEmpty(section.pages) && (
                        <div className="text-muted">{gettext('This section has no pages.')}</div>
                      )
                    }
                    {
                      !isEmpty(section.pages) && (
                        <ul className="list-unstyled font-small mb-0">
                          {
                            section.pages.map((page) => (
                              <li
                                key={page.id}
                                className={classNames({'continue': continuation && page.id == continuation.id})}
                              >
                                {
                                  page.show ? (
                                    <>
                                      <LocationLink
                                        title={page.title}
                                        location={{area: 'questionnaire', pageId: page.id}}
                                      >
                                        <Html html={page.title} />
                                      </LocationLink>
                                    </>
                                  ) : (
                                    <span
                                      className="text-muted cursor-not-allowed"
                                      onClick={(event => event.stopPropagation())}
                                    >
                                      <Html html={page.title} />
                                    </span>
                                  )
                                }
                              </li>
                            ))
                          }
                        </ul>
                      )
                    }
                  </div>
                  <Tooltip
                    title={<Html html={templates.project_questionnaire_overview_count_tooltip} />}
                    placement="top"
                  >
                    <div className="d-none d-md-block col-md-4">
                      <div className="row h-100">
                        <div className="col-md-6 border-start">
                          <div className="d-flex flex-column justify-content-center align-items-center h-100">
                            <p className="h3 text-center text-secondary">
                              {section.count}
                            </p>
                            <p className="h3 text-center text-secondary mb-0">
                              {gettext('Answers')}
                            </p>
                          </div>
                        </div>
                        <div className="col-md-6 border-start">
                          <div className="d-flex flex-column justify-content-center align-items-center h-100">
                            <p className="h3 text-center text-secondary">
                              {section.total}
                            </p>
                            <p className="h3 text-center text-secondary mb-0">
                              {gettext('Questions')}
                            </p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </Tooltip>
                </div>
              </div>
            </div>
          </div>
        ))
      }

      <UploadModal
        show={uploadModal.show}
        uploadImports={uploadImports}
        uploadError={uploadError}
        onUpload={handleUpload}
        onClose={uploadModal.close}
      />
    </div>
  )
}

export default QuestionnaireOverview
