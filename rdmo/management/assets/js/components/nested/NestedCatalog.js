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
import Catalog from '../element/Catalog'
import Section from '../element/Section'

const NestedCatalog = ({ catalog }) => {
  const dispatch = useDispatch()

  const [filterString, setFilterString] = useConfig('filter.catalog.search', '')
  const [filterUriPrefix, setFilterUriPrefix] = useConfig('filter.catalog.uri_prefix', '')

  const toggleSections = () => dispatch(toggleDescendants(catalog, 'sections'))
  const togglePages = () => dispatch(toggleDescendants(catalog, 'pages'))
  const toggleQuestionSets = () => dispatch(toggleDescendants(catalog, 'questionsets'))

  const [displayUriCatalogs, toggleDisplayUriCatalogs] = useConfigToggle('display.uri.catalogs', true)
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
          <Catalog catalog={catalog} display="plain" backButton={true} />
        </div>

        <div className="card-body">
          <div className="mb-lg-2">
            <div className="row">
              <div className="col-sm-8">
                <FilterString
                  value={filterString} onChange={setFilterString}
                  label={gettext('Filter catalogues')} />
              </div>
              <div className="col-sm-4">
                <FilterUriPrefix
                  value={filterUriPrefix} onChange={setFilterUriPrefix}
                  options={getUriPrefixes(catalog.elements)} />
              </div>
            </div>
          </div>
          <div className="d-flex flex-wrap gap-2">
            <Dropdown
              label={gettext('Show URIs')} autoClose="outside"
              items={
                [
                  { label: gettext('Catalogues'), active: displayUriCatalogs, onClick: toggleDisplayUriCatalogs },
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
                  { label: gettext('Sections'), onClick: toggleSections },
                  { label: gettext('Pages'), onClick: togglePages },
                  { label: gettext('Question sets'), onClick: toggleQuestionSets }
                ]
              } />
          </div>
        </div>
      </div>

      <div className="card-body border-top pt-0">
        {
          !isEmpty(catalog.elements) &&
          <Drop element={catalog.elements[0]} indent={0} mode="before" />
        }
        {
          catalog.elements.map((section, index) => {
            const sectionInfo = catalog.sections.find(info => info.section === section.id)
            const sectionOrder = sectionInfo ? sectionInfo.order : undefined

            return (
              <Section
                key={index}
                section={section}
                parent={{ catalog }}
                display="nested"
                filter="catalog"
                indent={0}
                order={sectionOrder}
              />
            )
          })
        }
      </div>
    </div>
  )
}

NestedCatalog.propTypes = {
  catalog: PropTypes.object.isRequired
}

export default NestedCatalog
