import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch } from 'react-redux'

import {
  selectChangedElements, selectElements, showChangedElements, showElements
} from '../../../actions/importActions'
import { getOptions } from '../../../utils/imports'

import Dropdown from '../../common/Dropdown'

const ImportButtons = ({ elements }) => {
  const dispatch = useDispatch()

  const select = getOptions(elements, 'import')
  const show = getOptions(elements, 'show')

  // options which would not change anything are disabled
  const item = (enabled, label, action, value) => ({
    label, disabled: !enabled, onClick: () => dispatch(action(value))
  })

  return (
    <div className="d-flex flex-wrap gap-2">
      <Dropdown
        label={gettext('Select')} items={
          [
            item(select.allTrue, gettext('Select all'), selectElements, true),
            item(select.changedTrue, gettext('Select changed'), selectChangedElements, true),
            item(select.allFalse, gettext('Deselect all'), selectElements, false),
            item(select.changedFalse, gettext('Deselect changed'), selectChangedElements, false)
          ]
        } />
      <Dropdown
        label={gettext('Show')} items={
          [
            item(show.allTrue, gettext('Show all'), showElements, true),
            item(show.changedTrue, gettext('Show changes'), showChangedElements, true),
            item(show.allFalse, gettext('Hide all'), showElements, false),
            item(show.changedFalse, gettext('Hide changes'), showChangedElements, false)
          ]
        } />
    </div>
  )
}

ImportButtons.propTypes = {
  elements: PropTypes.array.isRequired
}

export default ImportButtons
