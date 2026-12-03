import React from 'react'
import PropTypes from 'prop-types'

import HierarchyNode from './HierarchyNode'

const HierarchyTree = ({ hierarchy }) => (
  <ul className="project-hierarchy">
    <HierarchyNode node={hierarchy} />
  </ul>
)

HierarchyTree.propTypes = {
  hierarchy: PropTypes.object.isRequired
}

export default HierarchyTree
