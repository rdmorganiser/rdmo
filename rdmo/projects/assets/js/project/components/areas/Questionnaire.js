import React from 'react'
import { useSelector } from 'react-redux'
import { isNil } from 'lodash'

import QuestionnaireDone from './questionnaire/QuestionnaireDone'
import QuestionnaireMain from './questionnaire/QuestionnaireMain'
import QuestionnaireOverview from './questionnaire/QuestionnaireOverview'

const Questionnaire = () => {
  const { pageId } = useSelector((state) => state.location)

  return (
    <div className="project-questionnaire">
      {
        isNil(pageId) ? (
          <QuestionnaireOverview />
        ) : (
          <QuestionnaireMain />
        )
      }
      <QuestionnaireDone />
    </div>
  )
}

export default Questionnaire
