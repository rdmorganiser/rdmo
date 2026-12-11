import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'
import classNames from 'classnames'
import isEmpty from 'lodash/isEmpty'

import { useConfig } from 'rdmo/core/assets/js/hooks'

import Html from 'rdmo/core/assets/js/components/Html'

import { createElement, dropElement, fetchElement, patchElement, toggleElements } from '../../actions/elementActions'
import useFilterElement from '../../hooks/useFilterElement'
import { buildApiPath, buildPath } from '../../utils/location'

import { BackButton } from '../common/Buttons'
import { Drag, Drop } from '../common/DragAndDrop'
import { ElementErrors } from '../common/Errors'
import { ReadOnlyIcon } from '../common/Icons'
import {
  AddLink, CodeLink, CopyLink, EditLink, ExportLink,
  LockedLink, NestedLink, ShowElementsLink
} from '../common/Links'

import Page from './Page'


const Section = ({
  section,
  display = 'list',
  indent = 0,
  filter = false,
  filterEditors = false,
  order,
  backButton = false
}) => {
  const dispatch = useDispatch()

  const settings = useSelector((state) => state.settings)

  const showElement = useFilterElement(filter, false, filterEditors, section)
  const [showElements] = useConfig(`display.elements.sections.${section.id}`, true)

  const editUrl = buildPath('sections', section.id)
  const copyUrl = buildPath('sections', section.id, 'copy')
  const nestedUrl = buildPath('sections', section.id, 'nested')
  const exportUrl = buildApiPath('questions', 'sections', section.id, 'export')

  const fetchEdit = () => dispatch(fetchElement('sections', section.id))
  const fetchCopy = () => dispatch(fetchElement('sections', section.id, 'copy'))
  const fetchNested = () => dispatch(fetchElement('sections', section.id, 'nested'))
  const toggleLocked = () => dispatch(patchElement('sections', { id: section.id, locked: !section.locked }))
  const toggleShowElements = () => dispatch(toggleElements(section))

  const createPage = () => dispatch(createElement('pages', { section }))

  const [displayUriSections] = useConfig('display.uri.sections', true)

  const elementNode = (
    <div className={classNames('d-flex flex-column gap-1', { 'mb-1': backButton })}>
      <div className="d-flex flex-column flex-sm-row align-items-sm-center gap-1 gap-sm-2">
        <strong>{gettext('Section')}</strong>
        <div className="flex-grow-1">
          <Html html={section.title} />
        </div>

        <div className="d-flex align-items-center gap-1">
          <ReadOnlyIcon title={gettext('This section is read only')} show={section.read_only} />
          <NestedLink
            title={gettext('View section nested')}
            href={nestedUrl} onClick={fetchNested}
            show={display != 'nested'}
          />
          <ShowElementsLink showElements={showElements} show={display == 'nested'} onClick={toggleShowElements} />
          <EditLink title={gettext('Edit section')} href={editUrl} onClick={fetchEdit} />
          <CopyLink title={gettext('Copy section')} href={copyUrl} onClick={fetchCopy} />
          <AddLink title={gettext('Add page')} onClick={createPage} disabled={section.read_only} />
          <LockedLink
            title={
              section.locked ? gettext('Unlock section') : gettext('Lock section')
            }
            locked={section.locked} onClick={toggleLocked} disabled={section.read_only}
          />
          <ExportLink
            title={gettext('Export section')} exportUrl={exportUrl}
            exportFormats={settings.export_formats} full={true} />
          <Drag element={section} show={display == 'nested'} />
        </div>

        {backButton && <BackButton />}
      </div>
      {
        displayUriSections &&
        <CodeLink type="questions" uri={section.uri} href={editUrl} onClick={() => fetchEdit()} order={order} />
      }
      <ElementErrors element={section} />
    </div>
  )

  switch (display) {
    case 'list':
      return showElement && (
        <li className="list-group-item">
          {elementNode}
        </li>
      )
    case 'nested':
      return (
        <div className="position-relative">
          {
            showElement && (
              <Drop element={section}>
                <div className="card mt-2" style={{ marginLeft: `calc(${indent} * var(--indent-factor))` }}>
                  <div className="card-body">
                    {elementNode}
                  </div>
                </div>
              </Drop>
            )
          }
          {
            !isEmpty(section.elements) && (
              <Drop
                element={section.elements[0]} indent={indent + 1} mode="before"
                dropElement={(...args) => dispatch(dropElement(...args))} />
            )
          }
          {
            showElements && section.elements.map((page, index) => {
              const pageInfo = section.pages.find(info => info.page === page.id)
              const pageOrder = pageInfo ? pageInfo.order : undefined

              return (
                <Page
                  key={index}
                  page={page}
                  display="nested"
                  filter={filter}
                  indent={indent + 1}
                  order={pageOrder}
                />
              )
            })
          }
          <Drop element={section} indent={indent} mode="after" />
        </div>
      )
    case 'plain':
      return elementNode
  }
}

Section.propTypes = {
  section: PropTypes.object.isRequired,
  display: PropTypes.string,
  indent: PropTypes.number,
  filter: PropTypes.string,
  filterEditors: PropTypes.bool,
  order: PropTypes.number,
  backButton: PropTypes.bool
}

export default Section
