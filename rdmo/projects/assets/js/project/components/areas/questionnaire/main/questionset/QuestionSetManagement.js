import React from 'react'
import PropTypes from 'prop-types'
import { useSelector } from 'react-redux'

import { Html, Tooltip } from 'rdmo/core/assets/js/components'
import { useConfig } from 'rdmo/core/assets/js/hooks'
import { baseUrl } from 'rdmo/core/assets/js/utils/meta'
import { selectPermissions } from 'rdmo/projects/assets/js/common/selectors/permissions'

const QuestionSetManagement = ({ questionset }) => {
  const [showManagement] = useConfig('showManagement', false)
  const templates = useSelector((state) => state.templates)
  const perms = useSelector(selectPermissions)

  return showManagement && perms.can_view_management && (
    <div className="project-questionnaire-management mb-2">
      <div className="border p-2 rounded-2">
        <div className="float-end">
          <Tooltip title={<Html html={templates.project_questionnaire_management_tooltip} />} placement="bottom">
            <i className="bi bi-info-circle text-muted cursor-help" tabIndex={0} />
          </Tooltip>
        </div>

        <ul className="d-flex flex-column gap-1 list-unstyled mb-0">
          <li>
            <a href={`${baseUrl}/management/questionsets/${questionset.id}/`} target="_blank" rel="noreferrer">
              <code className="code-questions">{questionset.uri}</code>
            </a>
          </li>
          {
            questionset.conditions.map((condition, conditionIndex) => (
              <li key={conditionIndex}>
                <a href={`${baseUrl}/management/conditions/${condition.id}/`} target="_blank" rel="noreferrer">
                  <code className="code-conditions">{condition.uri}</code>
                </a>
              </li>
            ))
          }
        </ul>
      </div>
    </div>
  )
}

QuestionSetManagement.propTypes = {
  questionset: PropTypes.object.isRequired
}

export default QuestionSetManagement
