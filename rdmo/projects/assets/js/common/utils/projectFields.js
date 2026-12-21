import { isEmpty, isNil, mapValues, pick } from 'lodash'

import { getErrorMessage } from '../../project/utils/question'

import ValueFactory from '../../project/factories/ValueFactory'

// create an (unsaved) value for a project field, optionally with the defaults of the question
const createFieldValue = (question, withDefaults = false) => ValueFactory.create({
  attribute: question.attribute,
  text: withDefaults ? question.default_text : '',
  option: withDefaults ? question.default_option : null,
  external_id: withDefaults ? question.default_external_id : '',
  unit: question.unit,
  value_type: question.value_type
})

// check if the value of a project field is empty, i.e. it has no text, option or external_id
const isEmptyFieldValue = (value) => (
  isNil(value) || (isEmpty(value.text) && isNil(value.option) && isEmpty(value.external_id))
)

// the errors for a project field are nested, e.g. { text: ['...'], option: ['...'] },
// they are shown using the same message as in the questionnaire
const flattenFieldErrors = (errors) => (
  isEmpty(errors) ? [] : [getErrorMessage('ValidationError', errors)]
)

// take id, created and updated of the saved fields from the response (for the next conflict check),
// but keep the input, which might have changed while the request was running
const updateSavedFields = (fields, savedFields, responseFields) => ({
  ...fields,
  ...mapValues(savedFields, (value, key) => ({
    ...fields[key],
    ...pick(responseFields?.[key], ['id', 'created', 'updated'])
  }))
})

export {
  createFieldValue,
  flattenFieldErrors,
  isEmptyFieldValue,
  updateSavedFields
}
