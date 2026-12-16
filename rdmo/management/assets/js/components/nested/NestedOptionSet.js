import React from 'react'
import PropTypes from 'prop-types'

import { useConfig, useConfigToggle } from 'rdmo/core/assets/js/hooks'

import { getUriPrefixes } from '../../utils/filter'

import Dropdown from '../common/Dropdown'
import { FilterString, FilterUriPrefix } from '../common/Filter'
import Option from '../element/Option'
import OptionSet from '../element/OptionSet'

const NestedOptionSet = ({ optionset }) => {
  const [filterString, setFilterString] = useConfig('filter.optionset.search', '')
  const [filterUriPrefix, setFilterUriPrefix] = useConfig('filter.optionset.uri_prefix', '')

  const [displayUriOptions, toggleDisplayUriOptions] = useConfigToggle('display.uri.options', true)

  return (
    <div className="card card-tile card-nested">
      <div className="card-sticky">
        <div className="card-header">
          <OptionSet optionset={optionset} display="plain" backButton={true} />
        </div>

        <div className="card-body">
          <div className="mb-lg-2">
            <div className="row">
              <div className="col-sm-8">
                <FilterString
                  value={filterString} onChange={setFilterString}
                  label={gettext('Filter option sets')} />
              </div>
              <div className="col-sm-4">
                <FilterUriPrefix
                  value={filterUriPrefix} onChange={setFilterUriPrefix}
                  options={getUriPrefixes(optionset.elements)} />
              </div>
            </div>
          </div>
          <Dropdown
            label={gettext('Show URIs')} autoClose="outside"
            items={
              [
                { label: gettext('Options'), active: displayUriOptions, onClick: toggleDisplayUriOptions }
              ]
            } />
        </div>
      </div>

        <div className="card-body border-top pt-0">
          {
            optionset.elements.map((option, index) => (
              <Option
                key={index} option={option} parent={{ optionset }}
                display="nested" filter="optionset" indent={1} />
            ))
          }
        </div>
      </div>
    </>
  )
}

NestedOptionSet.propTypes = {
  optionset: PropTypes.object.isRequired
}

export default NestedOptionSet
