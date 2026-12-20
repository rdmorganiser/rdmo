import React from 'react'
import { useSelector } from 'react-redux'
import { isEmpty } from 'lodash'

import Html from 'rdmo/core/assets/js/components/Html'

const PageHelp = () => {
  const page = useSelector((state) => state.questionnaire.page)

  return !isEmpty(page.help) && (
    <div className="project-questionnaire-page-help help-text mb-3" >
      <Html html={page.help} />
    </div>
  )
}

export default PageHelp
