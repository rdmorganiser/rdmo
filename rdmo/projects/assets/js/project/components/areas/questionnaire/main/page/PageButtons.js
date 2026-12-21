import React from 'react'
import { useDispatch, useSelector } from 'react-redux'

import { navigateDashboard } from '../../../../../actions/navigationActions'
import { showDone } from '../../../../../actions/questionnaireActions'

const PageButtons = () => {
  const dispatch = useDispatch()
  const page = useSelector((state) => state.questionnaire.page)

  return (
    <div className="project-questionnaire-page-buttons">
      <div className="d-flex">
        {
          page.prev_page && (
            <button
              type="button"
              onClick={() => dispatch(navigateDashboard({ area: 'questionnaire', pageId: page.prev_page}, true))}
              disabled={!page.prev_page}
              className="btn btn-outline-primary"
            >
              {gettext('Back')}
            </button>
          )
        }
        {
          page.next_page ? (
            <button
              type="button"
              onClick={() => dispatch(navigateDashboard({ area: 'questionnaire', pageId: page.next_page}))}
              className="btn btn-primary ms-auto"
            >
              {gettext('Proceed')}
            </button>
          ) : (
            <button
              type="button"
              onClick={() => dispatch(showDone())}
              className="btn btn-primary ms-auto"
            >
              {gettext('Complete questionnaire')}
            </button>
          )
        }
      </div>
    </div>
  )
}

export default PageButtons
