import React from 'react'
import PropTypes from 'prop-types'

import { Modal } from 'rdmo/core/assets/js/components'
import { stripTags } from 'rdmo/core/assets/js/utils/html'

import Select from 'rdmo/core/assets/js/components/forms/Select'

import { LocationLink } from '../../helper'

import IssueDate from '../../../../common/components/IssueDate'

const IssueModal = ({
  canChangeIssue = false,
  canSendIssue = false,
  issue,
  onClose,
  onSend,
  onStatusChange,
}) => {

  const statusOptions = [
    { value: 'open', label: gettext('Open') },
    { value: 'closed', label: gettext('Closed') },
    { value: 'in_progress', label: gettext('In progress') },
  ]

  return (
    <Modal
      show
      title={issue.task.title}
      onClose={onClose}
      footerChildren={
        canSendIssue && (
          <button type="button" className="btn btn-outline-primary me-auto" onClick={onSend}>
            {gettext('Send task')}
          </button>
        )
      }
    >
      <div className="d-flex flex-column gap-3">
        <div className="row">
          <div className="col-lg-8 mb-3 mb-lg-0">
            {issue.task.text}
          </div>
          <div className="col-lg-4">
            <div className="d-flex flex-column gap-3">
              <Select
                isDisabled={!canChangeIssue}
                label={gettext('Status')}
                options={statusOptions}
                value={issue.status}
                onChange={onStatusChange}
              />
              {
                issue.dates?.length > 0 && (
                  <div>
                    <div className="fw-bold font-sm mb-1">{gettext('Dates')}</div>
                    <div className="d-flex flex-column gap-1">
                      {
                        issue.dates.map((date, index) => (
                          <div key={index}>
                            <IssueDate date={date} />
                          </div>
                        ))
                      }
                    </div>
                  </div>
                )
              }
            </div>
          </div>
        </div>
        {
          issue.resources?.length > 0 && (
            <div>
              <div className="fw-bold mb-1">{gettext('External resources for this task')}</div>
              <ul className="mb-0">
                {
                  issue.resources.map((resource) => (
                    <li key={resource.id}>
                      <a href={resource.url} target="_blank" rel="noopener noreferrer">{resource.url}</a>
                    </li>
                  ))
                }
              </ul>
            </div>
          )
        }
        {
          issue.questions?.length > 0 && (
            <div>
              <div className="fw-bold mb-0">
                {gettext('Why is this task shown?')}
              </div>
              <div className="help-text mb-2">
                {gettext('This task is shown based on your answers to the following questions.')}
              </div>
              <ul className="d-flex flex-column gap-2 mb-0">
                {
                  issue.questions.map((question) => (
                    <li key={question.id}>
                      {
                        question.pages?.map((page) => {
                          const label = stripTags(interpolate(
                            gettext('Go to question "%s" on page "%s" in the questionnaire'),
                            [question.text, page.title]
                          ))

                          return (
                            <div key={page.id} className="d-flex justify-content-between gap-2">
                              <strong>{question.text}</strong>
                              <LocationLink
                                title={label}
                                aria-label={label}
                                location={{ area: 'questionnaire', pageId: page.id }}
                              >
                                <i className="bi bi-clipboard-check" aria-hidden="true"></i>
                              </LocationLink>
                            </div>
                          )
                        })
                      }
                      {
                        issue.task.conditions?.length > 0 && (
                          issue.task.conditions
                            ?.filter((condition) => condition.source === question.attribute)
                            .map((condition) => (
                              <div key={condition.id}>
                                {condition.relation_label}
                                {' '}
                                {condition.target_option_text || condition.target_text}
                              </div>
                            ))
                        )
                      }
                    </li>
                  ))
                }
              </ul>
            </div>
          )
        }
      </div>
    </Modal>
  )
}

IssueModal.propTypes = {
  canChangeIssue: PropTypes.bool,
  canSendIssue: PropTypes.bool,
  issue: PropTypes.object.isRequired,
  onClose: PropTypes.func.isRequired,
  onSend: PropTypes.func.isRequired,
  onStatusChange: PropTypes.func.isRequired,
}

export default IssueModal
