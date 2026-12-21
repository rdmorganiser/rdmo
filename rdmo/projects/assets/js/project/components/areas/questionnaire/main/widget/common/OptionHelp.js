import React from 'react'
import PropTypes from 'prop-types'

import Html from 'rdmo/core/assets/js/components/Html'

const OptionHelp = ({ option }) => {
  return <Html className="d-block help-text" html={option.help} />
}

OptionHelp.propTypes = {
  option: PropTypes.object.isRequired
}

export default OptionHelp
