import React from 'react'
import PropTypes from 'prop-types'
import classNames from 'classnames'
import { useDebouncedCallback } from 'use-debounce'
import { isNil } from 'lodash'

import { debounceDelayShort } from 'rdmo/core/assets/js/utils/constants'

import useAdditionalInputs from '../../../../../hooks/useAdditionalInputs'
import useIdle from '../../../../../hooks/useIdle'
import { getQuestionCheckboxId } from '../../../../../utils/question'

import AdditionalTextareaInput from './common/AdditionalTextareaInput'
import AdditionalTextInput from './common/AdditionalTextInput'
import OptionHelp from './common/OptionHelp'
import OptionText from './common/OptionText'

const CheckboxInput = ({
  question, value, currentSet, option, optionIndex, disabled, onCreate, onUpdate, onDelete
}) => {
  const id = getQuestionCheckboxId(question, currentSet, option)
  const [getAdditionalInput, setAdditionalInput] = useAdditionalInputs(value, [option])
  const [idle, setIdle] = useIdle([value])

  const checked = !isNil(value)

  const classnames = classNames('form-check', {
    'text-muted': disabled
  })

  const handleCreate = (option, optionIndex, additionalInput) => {
    if (option.has_provider) {
      onCreate([{
        external_id: option.id,
        text: option.text,
        collection_index: optionIndex
      }])
    } else {
      onCreate([{
        option: option.id,
        text: additionalInput || option.default_text || '',
        collection_index: optionIndex
      }])
    }
  }

  const handleChange = () => {
    if (idle) {
      setIdle(false)
      handleAdditionalInputChange.cancel()

      if (checked) {
        onDelete(value)
        setAdditionalInput(option, '')
      } else {
        handleCreate(option, optionIndex, getAdditionalInput(option))
      }
    }
  }

  const handleAdditionalInputChange = useDebouncedCallback((value, option, additionalInput) => {
    if (checked) {
      if (option.has_provider) {
        onUpdate(value, {
          text: option.text,
          external_id: option.id,
          unit: question.unit,
          value_type: question.value_type
        })
      } else {
        onUpdate(value, {
          text: additionalInput,
          option: option.id,
          unit: question.unit,
          value_type: question.value_type
        })
      }
    } else {
      handleCreate(option, optionIndex, additionalInput)
    }
  }, debounceDelayShort)

  return (
    <div className={classnames}>
      <input
        id={id}
        type="checkbox"
        className="form-check-input"
        checked={checked}
        disabled={disabled}
        aria-label={option.text}
        onChange={() => handleChange()}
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
}

CheckboxInput.propTypes = {
  question: PropTypes.object,
  value: PropTypes.object,
  currentSet: PropTypes.object.isRequired,
  option: PropTypes.object,
  optionIndex: PropTypes.number,
  disabled: PropTypes.bool,
  onCreate: PropTypes.func.isRequired,
  onUpdate: PropTypes.func.isRequired,
  onDelete: PropTypes.func.isRequired
}

export default CheckboxInput
