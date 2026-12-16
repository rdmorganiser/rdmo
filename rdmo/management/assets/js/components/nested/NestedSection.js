import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch } from 'react-redux'
import { isEmpty } from 'lodash'

import { useConfig, useConfigToggle } from 'rdmo/core/assets/js/hooks'

import { toggleDescendants } from '../../actions/elementActions'
import { getUriPrefixes } from '../../utils/filter'

import { Drop } from '../common/DragAndDrop'
import Dropdown from '../common/Dropdown'
import { FilterString, FilterUriPrefix } from '../common/Filter'
import Page from '../element/Page'
import Section from '../element/Section'

const NestedSection = ({ section }) => {
  const dispatch = useDispatch()

  const [filterString, setFilterString] = useConfig('filter.section.search', '')
  const [filterUriPrefix, setFilterUriPrefix] = useConfig('filter.section.uri_prefix', '')

  const togglePages = () => dispatch(toggleDescendants(section, 'pages'))
  const toggleQuestionSets = () => dispatch(toggleDescendants(section, 'questionsets'))

  const [displayUriSections, toggleDisplayUriSections] = useConfigToggle('display.uri.sections', true)
  const [displayUriPages, toggleDisplayUriPages] = useConfigToggle('display.uri.pages', true)
  const [displayUriQuestionSets, toggleDisplayUriQuestionSets] = useConfigToggle('display.uri.questionsets', true)
  const [displayUriQuestions, toggleDisplayUriQuestions] = useConfigToggle('display.uri.questions', true)
  const [displayUriAttributes, toggleDisplayUriAttributes] = useConfigToggle('display.uri.attributes', true)
  const [displayUriConditions, toggleDisplayUriConditions] = useConfigToggle('display.uri.conditions', true)
  const [displayUriOptionSets, toggleDisplayUriOptionSets] = useConfigToggle('display.uri.optionsets', true)

  return (
    <div className="card card-tile card-nested">
      <div className="card-sticky">
        <div className="card-header">
          <Section section={section} display="plain" backButton={true} />
        </div>

        <div className="card-body">
          <div className="mb-lg-2">
            <div className="row">
              <div className="col-sm-8">
                <FilterString
                  value={filterString} onChange={setFilterString}
                  label={gettext('Filter sections')} />
              </div>
              <div className="col-sm-4">
                <FilterUriPrefix
                  value={filterUriPrefix} onChange={setFilterUriPrefix}
                  options={getUriPrefixes(section.elements)} />
              </div>
            </div>
          </div>
          <div className="d-flex flex-wrap gap-2">
            <Dropdown
              label={gettext('Show URIs')} autoClose="outside"
              items={
                [
                  { label: gettext('Sections'), active: displayUriSections, onClick: toggleDisplayUriSections },
                  { label: gettext('Pages'), active: displayUriPages, onClick: toggleDisplayUriPages },
                  {
                    label: gettext('Question sets'), active: displayUriQuestionSets,
                    onClick: toggleDisplayUriQuestionSets
                  },
                  { label: gettext('Questions'), active: displayUriQuestions, onClick: toggleDisplayUriQuestions },
                  { label: gettext('Attributes'), active: displayUriAttributes, onClick: toggleDisplayUriAttributes },
                  { label: gettext('Conditions'), active: displayUriConditions, onClick: toggleDisplayUriConditions },
                  { label: gettext('Option sets'), active: displayUriOptionSets, onClick: toggleDisplayUriOptionSets }
                ]
              } />
            <Dropdown
              label={gettext('Toggle elements')}
              items={
                [
                  { label: gettext('Pages'), onClick: togglePages },
                  { label: gettext('Question sets'), onClick: toggleQuestionSets }
                ]
              } />
          </div>
        </div>
      </div>

        <div className="card-body border-top pt-0">
          {
            !isEmpty(section.elements) &&
            <Drop element={section.elements[0]} indent={1} mode="before" />
          }
          {
            section.elements.map((page, index) => (
              <Page
                key={index} page={page} parent={{ section }}
                display="nested" filter="section" indent={1} />
            ))
          }
        </div>
      </div>
    </>
  )
}

NestedSection.propTypes = {
  section: PropTypes.object.isRequired
}

export default NestedSection
