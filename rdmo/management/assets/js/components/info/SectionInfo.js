import React from 'react'
import PropTypes from 'prop-types'
import { useDispatch, useSelector } from 'react-redux'

import Html from 'rdmo/core/assets/js/components/Html'

import { fetchElement } from '../../actions/elementActions'
import useBool from '../../hooks/useBool'
import { buildPath } from '../../utils/location'

import { CodeLink, ExtendLink } from '../common/Links'

const SectionInfo = ({ section }) => {
  const dispatch = useDispatch()

  const elements = useSelector((state) => state.elements)

  const [showCatalogs, toggleCatalogs] = useBool(false)

  const catalogs = elements.catalogs.filter(e => section.catalogs.includes(e.id))

  const fetchCatalog = (catalog) => dispatch(fetchElement('catalogs', catalog.id))

  return (
    <div className="mb-2">
      <p className="mb-1">
        <Html html={
          interpolate(ngettext(
            'This section is used in <b>one catalogue</b>.',
            'This section is used in <b>%s catalogues</b>.',
            catalogs.length), [catalogs.length])
        } />
        {catalogs.length > 0 && <ExtendLink extend={showCatalogs} onClick={toggleCatalogs} />}
      </p>
      {
        showCatalogs && catalogs.map((catalog, index) => (
          <p className="mb-1" key={index}>
            <CodeLink
              type="questions" uri={catalog.uri} href={buildPath('catalogs', catalog.id)}
              onClick={() => fetchCatalog(catalog)} />
          </p>
        ))
      }
    </div>
  )
}

SectionInfo.propTypes = {
  section: PropTypes.object.isRequired
}

export default SectionInfo
