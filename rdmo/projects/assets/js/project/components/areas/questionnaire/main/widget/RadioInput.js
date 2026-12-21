import React from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'
import { isEmpty } from 'lodash'

import { debounceDelayShort } from 'rdmo/core/assets/js/utils/constants'

import useAdditionalInputs from '../../../../../hooks/useAdditionalInputs'
import { getQuestionHelpId, getQuestionTextId } from '../../../../../utils/question'
import { isDefaultValue } from '../../../../../utils/value'

import AdditionalTextareaInput from './common/AdditionalTextareaInput'
import AdditionalTextInput from './common/AdditionalTextInput'
import OptionHelp from './common/OptionHelp'
import OptionText from './common/OptionText'

const RadioInput = ({ question, value, currentSet, options, buttons, disabled, onChange, debounce = true }) => {
  const [getAdditionalInput, setAdditionalInput] = useAdditionalInputs(value, options)

  const handleChange = (option) => {
    handleAdditionalInputChange.cancel()

    if (option.has_provider) {
      onChange(value, {
        text: option.text,
        external_id: option.id,
        unit: question.unit,
        value_type: question.value_type
      })
    } else {
      onChange(value, {
        text: getAdditionalInput(option) || option.default_text || '',
        option: option.id,
        unit: question.unit,
        value_type: question.value_type
      })
    }
  }

  const handleAdditionalInputChange = useDebouncedCallback((value, option, additionalInput) => {
    onChange(value, {
      option: option.id,
      text: additionalInput,
      unit: question.unit,
      value_type: question.value_type
    })
  }, debounce ? debounceDelayShort : 0)

  const classnames = classNames('options flex-grow-1', {
    'text-muted': disabled,
    'default': isDefaultValue(question, value)
  })

  return (
    <div className="project-questionnaire-input radio-input">
      <fieldset
        className={classnames}
        aria-labelledby={getQuestionTextId(question, currentSet)}
        aria-describedby={getQuestionHelpId(question, currentSet)}>
        {buttons}
        {
          isEmpty(options) ? (
            <div className="text-muted">{gettext('No options are available.')}</div>
          ) : (
            options.map((option, optionIndex) => {
              const id = `radio-${value.tmp_id || value.id}-${option.id}`

              return (
                <div key={optionIndex} className="form-check">
                  <input
                    id={id}
                    type="radio"
                    className="form-check-input"
                    checked={option.has_provider ? (value.external_id === option.id) : (value.option === option.id)}
                    disabled={disabled}
                    aria-label={option.text}
                    onChange={() => handleChange(option)}
                  />
                  <label className="form-check-label" htmlFor={id}>
                    <OptionText option={option} />
                  </label>
                  <OptionHelp option={option} />
                  {
                    option.additional_input == 'text' && (
                      <AdditionalTextInput
                        className="mt-1"
                        inputValue={getAdditionalInput(option)}
                        disabled={disabled}
                        onChange={
                          (additionalInput) => {
                            setAdditionalInput(option, additionalInput)
                            handleAdditionalInputChange(value, option, additionalInput)
                          }
                        }
                      />
                    )
                  }
                  {
                    option.additional_input == 'textarea' && (
                      <AdditionalTextareaInput
                        className="mt-1"
                        inputValue={getAdditionalInput(option)}
                        disabled={disabled}
                        onChange={
                          (additionalInput) => {
                            setAdditionalInput(option, additionalInput)
                            handleAdditionalInputChange(value, option, additionalInput)
                          }
                        }
                      />
                    )
                  }
                </div>
              )
            })
          )
        }
      </fieldset>
    </div>
  )
}

RadioInput.propTypes = {
  question: PropTypes.object.isRequired,
  value: PropTypes.object.isRequired,
  currentSet: PropTypes.object.isRequired,
  options: PropTypes.array.isRequired,
  buttons: PropTypes.node,
  disabled: PropTypes.bool.isRequired,
  onChange: PropTypes.func.isRequired,
  debounce: PropTypes.bool,
}

export default RadioInput
