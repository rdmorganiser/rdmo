import React from 'react'
import PropTypes from 'prop-types'

import { baseUrl } from 'rdmo/core/assets/js/utils/meta'

const HierarchyNode = ({ node }) => {
  return (
    <li>
      {
        node.current ? (
          <strong aria-current="page">{node.title}</strong>
        ) : (
          node.permissions?.can_view_project ? (
            <a href={`${baseUrl}/projects/${node.id}/information/`}>{node.title}</a>
          ) : (
            <span className="text-muted">{node.title}</span>
          )
        )
      }
      {
        node.children?.length > 0 && (
          <ul>
            {node.children.map((child) => <HierarchyNode key={child.id} node={child} />)}
          </ul>
        )
      }
    </li>
  )
}

HierarchyNode.propTypes = {
  node: PropTypes.object.isRequired
}

export default HierarchyNode
