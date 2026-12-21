import React from 'react'
import { useSelector } from 'react-redux'
import { isEmpty } from 'lodash'

import { useModal } from 'rdmo/core/assets/js/hooks'
import { selectPermissions } from 'rdmo/projects/assets/js/common/selectors/permissions'

import MemberInviteModal from './members/MemberInviteModal'
import MemberTable from './members/MemberTable'

const Members = () => {
  const { show: showInvite, open: openInvite, close: closeInvite } = useModal()

  const { members, invites } = useSelector((state) => state.member)
  const perms = useSelector(selectPermissions)

  return (
    <>
      <div className="d-lg-flex justify-content-between align-items-center mb-5">
        <h1 className="mb-lg-0">{gettext('Project members')}</h1>
        {
          perms.can_add_invite && (
            <button type="button" className="btn link small" onClick={openInvite}>
              <i className="bi bi-plus" aria-hidden="true"></i> {gettext('Add member')}
            </button>
          )
        }
      </div>
      {
        !isEmpty(members) && (
          <MemberTable persons={members} type="members" />
        )
      }
      {
        !isEmpty(invites) && (
          <>
            <div className="d-flex justify-content-between align-items-center mt-5 mb-3">
              <h2 className="mb-0">{gettext('Invites')}</h2>
            </div>
            <MemberTable persons={invites} type="invites" />
          </>
        )
      }

      <MemberInviteModal show={showInvite} onClose={closeInvite} />
    </>
  )
}

export default Members
