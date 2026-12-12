import React from 'react'
import PropTypes from 'prop-types'
import { isEmpty, isNil } from 'lodash'

import Html from 'rdmo/core/assets/js/components/Html'

import { projectId } from '../../../utils/meta'
import { gatherOptions } from '../../../utils/options'
import { getQuestionHelpId, getQuestionTextId } from '../../../utils/question'

import DateInput from '../interview/main/widget/DateInput'
import RadioInput from '../interview/main/widget/RadioInput'
import RangeInput from '../interview/main/widget/RangeInput'
import SelectInput from '../interview/main/widget/SelectInput'
import TextareaInput from '../interview/main/widget/TextareaInput'
import TextInput from '../interview/main/widget/TextInput'
import YesNoInput from '../interview/main/widget/YesNoInput'

const ProjectField = ({ className, question, value, disabled = false, debounce = true, errors = [], onChange }) => {
  // checkbox and file widgets need more than one value or an upload, and are not supported.
  // the options of optionsets with providers are fetched for the project from the <meta> tag,
  // questions using them are not displayed when there is none (e.g. on the projects page)
  const supportedWidgetTypes = ['date', 'radio', 'range', 'select', 'select_creatable', 'text', 'textarea', 'yesno']
  const isSupported = (
    supportedWidgetTypes.includes(question.widget_type) &&
    !(question.optionsets.some(optionset => optionset.has_provider) && isNil(projectId))
  )
  if (!isSupported) {
    return null
  }

  const currentSet = { set_prefix: '', set_index: 0, element: question }

  const renderInput = () => {
    const props = { question, value, currentSet, disabled, onChange }

    switch (question.widget_type) {
      case 'date':
        return <DateInput {...props} />
      case 'radio':
        return <RadioInput {...props} options={gatherOptions(question, currentSet)} />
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
        errors.map((error, index) => (
          <div key={index} className="text-danger mt-1">{error}</div>
        ))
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
