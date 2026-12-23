import React from 'react'
import PropTypes from 'prop-types'
import { isEmpty, isNil } from 'lodash'

import Html from 'rdmo/core/assets/js/components/Html'

import { projectId } from '../../../utils/meta'
import { gatherOptions } from '../../../utils/options'
import { getQuestionHelpId, getQuestionTextId } from '../../../utils/question'

import DateInput from '../questionnaire/main/widget/DateInput'
import RadioInput from '../questionnaire/main/widget/RadioInput'
import RangeInput from '../questionnaire/main/widget/RangeInput'
import SelectInput from '../questionnaire/main/widget/SelectInput'
import TextareaInput from '../questionnaire/main/widget/TextareaInput'
import TextInput from '../questionnaire/main/widget/TextInput'
import YesNoInput from '../questionnaire/main/widget/YesNoInput'

const supportedWidgetTypes = [
  'date',
  'radio',
  'range',
  'select',
  'select_creatable',
  'text',
  'textarea',
  'yesno'
]

const ProjectField = ({ className, question, value, disabled = false, debounce = true, errors = [], onChange }) => {
  // the options of optionsets with providers are fetched for the project from the <meta> tag,
  // questions using them are not displayed when there is none (e.g. on the projects page)
  const isSupported = (
    supportedWidgetTypes.includes(question.widget_type) &&
    !(question.optionsets.some(optionset => optionset.has_provider) && isNil(projectId))
  )
  if (!isSupported) {
    return null
  }

  const currentSet = { set_prefix: '', set_index: 0, element: question }

  const renderInput = () => {
    const props = {
      question,
      value,
      currentSet,
      disabled: disabled || !!value.disabled,
      onChange
    }

    switch (question.widget_type) {
      case 'date':
        return <DateInput {...props} debounce={debounce} />
      case 'radio':
        return <RadioInput {...props} options={gatherOptions(question, currentSet)} debounce={debounce} />
      case 'range':
        return <RangeInput {...props} debounce={debounce} />
      case 'select':
        return <SelectInput {...props} options={gatherOptions(question, currentSet)} />
      case 'select_creatable':
        return <SelectInput {...props} options={gatherOptions(question, currentSet)} creatable />
      case 'text':
        return <TextInput {...props} debounce={debounce} />
      case 'textarea':
        return <TextareaInput {...props} debounce={debounce} />
      case 'yesno':
        return <YesNoInput {...props} />
    }
  }

  return (
    <div className={className}>
      <label className="form-label">
        <Html id={getQuestionTextId(question, currentSet)} html={question.text} />
      </label>
      {
        !isEmpty(question.help) && (
          <div className="form-text mb-2">
            <Html id={getQuestionHelpId(question, currentSet)} html={question.help} />
          </div>
        )
      }
      {renderInput()}
      {
        // same markup as QuestionError in the interview
        !isEmpty(errors) && (
          <ul className="project-questionnaire-error list-unstyled mb-0">
            {
              errors.map((error, index) => (
                <li key={index} className="text-danger">{error}</li>
              ))
            }
          </ul>
        )
      }
    </div>
  )
}

ProjectField.propTypes = {
  className: PropTypes.string,
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
  disabled: PropTypes.bool,
  debounce: PropTypes.bool,
  errors: PropTypes.array,
  onChange: PropTypes.func.isRequired
}

export default ProjectField
