"""Provider connection controls inside the existing local Publish wizard."""

import os

import streamlit as st

from course_kit.provider_connections import (
    ProjectPlan,
    create_project,
    create_repository,
    fingerprint,
    github_account,
    organizations,
    repository_plan,
)


def github_panel(root, repository):
    with st.expander("Connect GitHub or create a private repository"):
        st.caption("Use your existing GitHub CLI sign-in. No token is copied into Studio or course files.")
        st.link_button("GitHub sign-in instructions", "https://cli.github.com/manual/gh_auth_login")
        key = "github_connection_"
        if st.button("Check GitHub connection", key=key):
            st.session_state.pop(key + "account", None)
            try:
                st.session_state[key + "account"] = github_account()
            except ValueError as exc:
                st.warning(str(exc))
        login = st.session_state.get(key + "account")
        if not login:
            return
        st.success("Connected as " + login)
        if not repository:
            st.info("Enter the desired owner/repository above, then return here.")
            return
        try:
            digest = repository_plan(login, repository)
            if st.session_state.get("created_github_" + digest):
                st.success("Private repository created and verified in this session.")
                return
            st.write("Create a new empty private repository:", repository)
            if st.checkbox(
                "Approve creating this private repository in the selected account or organization", key=key + digest
            ):
                if st.button("Create private repository", key="create_" + digest):
                    actual = create_repository(login, repository, digest)
                    st.session_state["created_github_" + digest] = True
                    st.success("Verified private repository: " + actual)
        except ValueError as exc:
            st.warning(str(exc))


def supabase_panel(root, url):
    with st.expander("Connect Supabase and create a classroom project"):
        st.caption(
            "Use a scoped management token with organization/project read and project creation rights. "
            "The token is only used locally for this Studio session, not saved in course files."
        )
        st.link_button("Manage Supabase access tokens", "https://supabase.com/dashboard/account/tokens")
        st.text_input(
            "Management access token",
            type="password",
            key="supabase_management_token",
            value=st.session_state.get("supabase_session_token", ""),
            on_change=_remember_token,
        )
        token = st.session_state.get("supabase_session_token") or os.environ.get("SUPABASE_ACCESS_TOKEN", "")
        if st.button("Disconnect session token", key="supabase_disconnect_" + str(root), on_click=_disconnect):
            st.info("Session token cleared. Environment credentials, if set, are managed outside Studio.")
        key = "supabase_connection_" + str(root)
        if st.button("Check Supabase connection", key=key):
            st.session_state.pop("supabase_connection_orgs", None)
            try:
                st.session_state["supabase_connection_orgs"] = organizations(token)
                st.session_state["supabase_checked_token"] = fingerprint(token)
            except ValueError as exc:
                st.warning(str(exc))
        orgs = (
            st.session_state.get("supabase_connection_orgs", [])
            if (st.session_state.get("supabase_checked_token") == fingerprint(token))
            else []
        )
        if not orgs:
            return
        org = st.selectbox("Organization", orgs, key=key + "org")
        name = st.text_input("New isolated project name", key=key + "name")
        region = st.text_input("Supabase region code", value="eu-west-1", key=key + "region")
        password = st.text_input("New database password (20+ characters)", type="password", key=key + "password")
        plan = ProjectPlan(org, name, region, url)
        if not name or not password:
            return
        try:
            digest = plan.digest()
            st.write(f"New project: {name} · {org} · {region}")
            st.link_button("Review provider pricing", "https://supabase.com/pricing")
            st.caption("Project creation can incur charges. This does not configure SMTP, migrations or live sign-in.")
            approval = st.checkbox(
                "I reviewed costs and approve creating this new isolated project",
                key=key + digest + fingerprint(token, password),
            )
            if st.button("Create isolated Supabase project", key="create_" + digest, disabled=not approval):
                ref = create_project(plan, digest, token, password)
                st.session_state["created_project_" + str(root)] = ref
                st.success("Project created: " + ref + ". Wait for readiness before configuring storage.")
        except ValueError as exc:
            st.warning(str(exc))
        created = st.session_state.get("created_project_" + str(root))
        if created:
            st.link_button("Open new project", "https://supabase.com/dashboard/project/" + created)


def _remember_token():
    st.session_state["supabase_session_token"] = st.session_state.get("supabase_management_token", "")


def _disconnect():
    st.session_state.pop("supabase_management_token", None)
    st.session_state.pop("supabase_session_token", None)
    st.session_state.pop("supabase_checked_token", None)
    for key in list(st.session_state):
        if str(key).startswith("supabase_connection_"):
            st.session_state.pop(key, None)


def private_settings_panel(root, project, *, quick=False):
    """Optional first-time settings setup for the existing email-code path."""
    from course_kit.registry import load_course
    from course_kit.studio.private_settings import email_settings, save_settings, settings_digest

    with st.expander("Prepare private classroom settings without editing files"):
        path = root / ".streamlit/secrets.toml"
        if path.exists() or path.is_symlink():
            st.info("Private settings already exist. Studio will not overwrite them.")
            return
        if not project:
            st.info("Select the exact isolated Supabase project reference above first.")
            return
        key = "private_settings_" + str(root)
        st.caption(
            "Use the session pooler connection and verified Auth user IDs from your isolated project. "
            "No email addresses or credentials are published. Existing settings are never overwritten."
        )
        location = st.text_input("Private PostgreSQL connection URI", type="password", key=key + "db")
        publishable = st.text_input("Project publishable key", type="password", key=key + "pub")
        teacher = st.text_input("Verified instructor Auth user ID", key=key + "teacher").strip()
        learners = st.text_area("Verified learner Auth user IDs (one per line)", key=key + "learners")
        if not (location and publishable and teacher):
            return
        try:
            value = email_settings(
                load_course(root).course_id,
                project,
                location,
                publishable,
                teacher,
                [line.strip() for line in learners.splitlines() if line.strip()],
                weights={"part01/S01/reflection": 100} if quick else None,
            )
            digest = settings_digest(root, value)
            st.caption(
                "Creates only the ignored local .streamlit/secrets.toml. "
                "Configure grading separately if required; configure SMTP and provider accounts before testing."
            )
            if st.checkbox("Approve saving private settings for this isolated course", key=key + digest):
                if st.button("Save private classroom settings", key="save_" + digest):
                    save_settings(root, value, digest)
                    st.success("Private settings saved. Continue to the database readiness check.")
        except ValueError as exc:
            st.warning(str(exc))
