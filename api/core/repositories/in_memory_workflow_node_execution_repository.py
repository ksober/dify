import logging
from collections.abc import Sequence
from typing import Optional, Union

from core.workflow.entities.workflow_node_execution import (
    WorkflowNodeExecution,
    WorkflowNodeExecutionStatus,
)
from core.workflow.repositories.workflow_node_execution_repository import OrderConfig, WorkflowNodeExecutionRepository
from models import Account, CreatorUserRole, EndUser, WorkflowNodeExecutionTriggeredFrom

logger = logging.getLogger(__name__)


class InMemoryWorkflowNodeExecutionRepository(WorkflowNodeExecutionRepository):
    """
    In-memory implementation of the WorkflowNodeExecutionRepository.

    Stores executions in local memory (non-persistent).
    Useful for testing or local debugging.
    """

    def __init__(
        self,
        user: Union[Account, EndUser],
        app_id: Optional[str],
        triggered_from: Optional[WorkflowNodeExecutionTriggeredFrom],
    ):
        tenant_id: str | None = user.tenant_id if isinstance(user, EndUser) else user.current_tenant_id
        if not tenant_id:
            raise ValueError("User must have a tenant_id or current_tenant_id")
        self._tenant_id = tenant_id

        self._app_id = app_id
        self._triggered_from = triggered_from
        self._creator_user_id = user.id
        self._creator_user_role = CreatorUserRole.ACCOUNT if isinstance(user, Account) else CreatorUserRole.END_USER

        # In-memory store: list of all node executions
        self._store: list[WorkflowNodeExecution] = []

        # Optional cache keyed by node_execution_id
        self._node_execution_cache: dict[str, WorkflowNodeExecution] = {}

    def save(self, execution: WorkflowNodeExecution) -> None:
        """
        Save or update a WorkflowNodeExecution in memory.
        """
        # Replace if already exists
        existing = next((e for e in self._store if e.id == execution.id), None)
        if existing:
            self._store.remove(existing)

        self._store.append(execution)

        # Update cache
        if execution.node_execution_id:
            logger.debug(f"Updating cache for node_execution_id: {execution.node_execution_id}")
            self._node_execution_cache[execution.node_execution_id] = execution

    def get_by_node_execution_id(self, node_execution_id: str) -> Optional[WorkflowNodeExecution]:
        """
        Retrieve a WorkflowNodeExecution by its node_execution_id.
        """
        # Check cache
        if node_execution_id in self._node_execution_cache:
            logger.debug(f"Cache hit for node_execution_id: {node_execution_id}")
            return self._node_execution_cache[node_execution_id]

        # Search in store
        for execution in self._store:
            if execution.node_execution_id == node_execution_id:
                self._node_execution_cache[node_execution_id] = execution
                return execution

        return None

    def get_by_workflow_run(
        self,
        workflow_run_id: str,
        order_config: Optional[OrderConfig] = None,
    ) -> Sequence[WorkflowNodeExecution]:
        """
        Retrieve all node executions for a specific workflow run.
        """
        executions = [
            e for e in self._store
            if e.workflow_execution_id == workflow_run_id
        ]

        # Cache them
        for e in executions:
            if e.node_execution_id:
                self._node_execution_cache[e.node_execution_id] = e

        # Order if needed
        if order_config and order_config.order_by:
            for field in reversed(order_config.order_by):
                executions.sort(
                    key=lambda x: getattr(x, field, None),
                    reverse=(order_config.order_direction == "desc")
                )

        return executions

    def get_running_executions(self, workflow_run_id: str) -> Sequence[WorkflowNodeExecution]:
        """
        Get all running executions (status=RUNNING) for a given workflow run.
        """
        running = [
            e for e in self._store
            if e.workflow_execution_id == workflow_run_id and e.status == WorkflowNodeExecutionStatus.RUNNING
        ]

        for e in running:
            if e.node_execution_id:
                self._node_execution_cache[e.node_execution_id] = e

        return running

    def clear(self) -> None:
        """
        Clear all in-memory records for this repository context.
        """
        count = len(self._store)
        self._store.clear()
        self._node_execution_cache.clear()
        logger.info(
            f"Cleared {count} node executions from memory for tenant {self._tenant_id}"
            + (f" and app {self._app_id}" if self._app_id else "")
        )
