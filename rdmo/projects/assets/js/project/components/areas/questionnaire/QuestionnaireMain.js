import React from 'react'
import { useSelector } from 'react-redux'

import Html from 'rdmo/core/assets/js/components/Html'
import Template from 'rdmo/core/assets/js/components/Template'

import Contact from './main/Contact'
import Page from './main/page/Page'
import BackLink from './sidebar/BackLink'
import ManagementButton from './sidebar/ManagementButton'
import Navigation from './sidebar/Navigation'
import Progress from './sidebar/Progress'

const QuestionnaireMain = () => {
  const { page } = useSelector((state) => state.questionnaire)

  return page && (
    <div className="project-questionnaire-main">
      <h1 className="mb-5">
        <Html html={page.title} />
      </h1>
      <div className="row">
        <div className="col-md-9">
          <Page />
        </div>
        <div className="col-md-3">
          <div className="project-questionnaire-sidebar">
            <Template template="project_questionnaire_sidebar" />
            <Navigation />
            <Progress />
            <ManagementButton />
            <BackLink />
          </div>
        </div>
      </div>

      <Contact />
    </div>
  )
}

export default QuestionnaireMain
