import React from 'react'
import PropTypes from 'prop-types'
import isPlainObject from 'lodash/isPlainObject'
import isString from 'lodash/isString'
import truncate from 'lodash/truncate'

// the value is rendered as plain text, styled like the diff viewer (see .import-field-value in management.scss),
// since rendering the diff viewer for every field is too slow
const getText = (value) => {
  if (Array.isArray(value)) {
    return value.map((el) => el.uri).join('\n')
  } else if (isPlainObject(value)) {
    return value.uri ?? ''
  } else if (isString(value)) {
    return truncate(value, { length: 512 })
  } else {
    return ''
  }
}

const FieldRowValue = ({ value }) => (
  <div className="import-field-value">{getText(value)}</div>
)

FieldRowValue.propTypes = {
  value: PropTypes.any.isRequired,
}

export default FieldRowValue
