import logging
from typing import Optional, Union

from core.workflow.entities.workflow_execution import (
    WorkflowExecution,
)
from core.workflow.repositories.workflow_execution_repository import WorkflowExecutionRepository
from models import Account, CreatorUserRole, EndUser
from models.enums import WorkflowRunTriggeredFrom

logger = logging.getLogger(__name__)


class InMemoryWorkflowExecutionRepository(WorkflowExecutionRepository):
    """
    In-memory implementation of the WorkflowExecutionRepository interface.

    This implementation uses an internal dictionary to store workflow executions,
    indexed by execution ID. It's suitable for testing or single-instance use cases,
    and does not persist any data across restarts.
    """

    def __init__(
        self,
        user: Union[Account, EndUser],
        app_id: Optional[str],
        triggered_from: Optional[WorkflowRunTriggeredFrom],
    ):
        """
        Initialize the repository with user and application context.

        Args:
            user: Account or EndUser object containing tenant_id
            app_id: Optional app ID for filtering (not used in-memory)
            triggered_from: Execution trigger source
        """
        tenant_id: str | None = user.tenant_id if isinstance(user, EndUser) else user.current_tenant_id
        if not tenant_id:
            raise ValueError("User must have a tenant_id or current_tenant_id")
        self._tenant_id = tenant_id

        self._app_id = app_id
        self._triggered_from = triggered_from
        self._creator_user_id = user.id
        self._creator_user_role = CreatorUserRole.ACCOUNT if isinstance(user, Account) else CreatorUserRole.END_USER

        # In-memory store: Key = execution ID, Value = WorkflowExecution domain model
        self._store: dict[str, WorkflowExecution] = {}

    def save(self, execution: WorkflowExecution) -> None:
        """
        Save or update a WorkflowExecution in memory.

        Args:
            execution: The WorkflowExecution domain entity to persist
        """
        logger.debug(f"保存execution到内存中: {execution.id_}")
        self._store[execution.id_] = execution

    def get(self, execution_id: str) -> Optional[WorkflowExecution]:
        """
        Retrieve a WorkflowExecution from memory by its ID.

        Args:
            execution_id: The workflow execution ID

        Returns:
            WorkflowExecution if found, otherwise None
        """
        logger.debug(f"从内存中获取execution: {execution_id}")
        return self._store.get(execution_id)
