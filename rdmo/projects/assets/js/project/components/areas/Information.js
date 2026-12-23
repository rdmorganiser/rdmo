import React from 'react'
import { useSelector } from 'react-redux'

import { selectPermissions } from 'rdmo/projects/assets/js/common/selectors/permissions'

import CopyProject from './information/CopyProject'
import HierarchyTree from './information/HierarchyTree'
import ProjectDeleteForm from './information/ProjectDeleteForm'
import ProjectForm from './information/ProjectForm'
import ProjectVisibilityForm from './information/ProjectVisibilityForm'

const Information = () => {
  const { hierarchy, project, catalogs } = useSelector((state) => state.project)
  const perms = useSelector(selectPermissions)

  return catalogs && hierarchy && (
    <div className="project-information">
      <div className="d-lg-flex justify-content-between align-items-center mb-5">
        <h1 className="mb-lg-0">{gettext('Project information')}</h1>
        <CopyProject project={project} />
      </div>


      <div className="card card-tile mb-4">
        <div className="card-body">
          <ProjectForm disabled={!perms.can_change_project} />
        </div>
      </div>

      {
        hierarchy.children?.length > 0 && (
          <div className="card card-tile mb-4">
            <div className="card-body">
              <h3>{gettext('Project hierarchy')}</h3>
              <HierarchyTree hierarchy={hierarchy} />
            </div>
          </div>
        )
      }

      {
        (perms.can_add_visibility || perms.can_change_visibility) && (
          <div className="card card-tile card-tile-primary mb-4">
            <div className="card-body">
              <ProjectVisibilityForm />
            </div>
          </div>
        )
      }

      {
        perms.can_delete_project && (
          <div className="card card-tile card-tile-danger mb-4">
            <div className="card-body">
              <ProjectDeleteForm />
            </div>
          </div>
        )
      }
    </div>
  )
}

export default Information
