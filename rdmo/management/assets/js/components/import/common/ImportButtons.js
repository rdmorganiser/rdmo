import React from 'react'
import PropTypes from 'prop-types'

import {
  selectChangedElements, selectElements, showChangedElements, showElements
} from '../../../actions/importActions'
import { getOptions } from '../../../utils/imports'

import ImportDropdown from './ImportDropdown'

const ImportButtons = ({ elements }) => {
  const select = getOptions(elements, 'import')
  const show = getOptions(elements, 'show')

  return (
    <div className="d-flex flex-wrap gap-2">
      <ImportDropdown
        label={gettext('Select')} items={
          [
            [select.allTrue, gettext('Select all'), selectElements, true],
            [select.changedTrue, gettext('Select changed'), selectChangedElements, true],
            [select.allFalse, gettext('Deselect all'), selectElements, false],
            [select.changedFalse, gettext('Deselect changed'), selectChangedElements, false]
          ]
        } />
      <ImportDropdown
        label={gettext('Show')} items={
          [
            [show.allTrue, gettext('Show all'), showElements, true],
            [show.changedTrue, gettext('Show changes'), showChangedElements, true],
            [show.allFalse, gettext('Hide all'), showElements, false],
            [show.changedFalse, gettext('Hide changes'), showChangedElements, false]
          ]
        } />
    </div>
  )
}

ImportButtons.propTypes = {
  elements: PropTypes.array.isRequired
}

export default ImportButtons
