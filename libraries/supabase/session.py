from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional

import requests

# Monkey patch SQLAlchemy's and_ function early to handle FieldComparison objects
try:
    import sqlalchemy

    # from sqlalchemy.sql.elements import ClauseElement

    _original_and = getattr(sqlalchemy, "and_", None)

    if _original_and:

        def patched_and(*clauses):
            """Patched version of SQLAlchemy's and_ that handles FieldComparison objects"""
            # Import here to avoid circular imports
            try:
                # from utils import FieldComparison
                from utils import and_ as utils_and

                # Check if any of the clauses are our FieldComparison objects
                our_clauses = []
                sqlalchemy_clauses = []

                for clause in clauses:
                    if hasattr(clause, "__class__") and "FieldComparison" in str(
                        type(clause)
                    ):
                        our_clauses.append(clause)
                    else:
                        sqlalchemy_clauses.append(clause)

                # If we have only our clauses, return our and_ function result
                if our_clauses and not sqlalchemy_clauses:
                    return utils_and(*our_clauses)

                # If we have mixed clauses, create a custom handler
                if our_clauses and sqlalchemy_clauses:

                    class MixedAndClause:
                        def __init__(self, our_clauses, sqlalchemy_clauses):
                            self.our_clauses = our_clauses
                            self.sqlalchemy_clauses = sqlalchemy_clauses
                            self.clauses = our_clauses + sqlalchemy_clauses

                    return MixedAndClause(our_clauses, sqlalchemy_clauses)

                # If we have only SQLAlchemy clauses, use the original function
                return _original_and(*sqlalchemy_clauses)
            except ImportError:
                # If utils import fails, fall back to original
                return _original_and(*clauses)

        # Replace SQLAlchemy's and_ with our patched version
        sqlalchemy.and_ = patched_and

except ImportError:
    pass


"""--------------------------------"""
"""           *INTERFACES*         """
"""--------------------------------"""


class ISupabaseAuth(ABC):
    @abstractmethod
    def get_headers(self) -> Dict[str, str]:
        pass

    @abstractmethod
    def validate_credentials(self) -> bool:
        pass


class ISupabaseQuery(ABC):
    @abstractmethod
    def filter(self, condition) -> "ISupabaseQuery":
        pass

    @abstractmethod
    def first(self) -> Optional[Any]:
        pass

    @abstractmethod
    def all(self) -> List[Any]:
        pass


"""--------------------------------"""
"""           *EXCEPTIONS*         """
"""--------------------------------"""


class SupabaseError(Exception):
    pass


class SupabaseAuthError(SupabaseError):
    pass


class SupabaseQueryError(SupabaseError):
    pass


"""--------------------------------"""
"""              *AUTH*            """
"""--------------------------------"""


class SupabaseCredentials:
    """Supabase OAuth credentials container"""

    def __init__(self, a_key: str, s_key: str, url: str):
        self.a_key = a_key
        self.s_key = s_key
        self.url = url

        if not all([a_key, s_key, url]):
            raise SupabaseAuthError("All credentials (a_key, s_key, url) are required")


class SupabaseAuth(ISupabaseAuth):
    """Supabase authentication provider"""

    def __init__(self, credentials: SupabaseCredentials):
        self.credentials = credentials

    def get_headers(self, prefer_return: str = None) -> Dict[str, str]:
        headers = {
            "apikey": self.credentials.s_key,
            "Authorization": f"Bearer {self.credentials.s_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if prefer_return:
            headers["Prefer"] = f"return={prefer_return}"
        return headers

    def validate_credentials(self) -> bool:
        # Basic validation - in production, you might want to test actual API call
        return (
            len(self.credentials.a_key) > 20
            and len(self.credentials.s_key) > 20
            and self.credentials.url.startswith("https://")
        )


"""--------------------------------"""
"""             *MODELS*           """
"""--------------------------------"""


class SupabaseModel:
    """Base model that mimics SQLAlchemy model behavior for Supabase"""

    __tablename__: str = ""

    def __init__(self, **kwargs):
        # Set attributes from kwargs
        for key, value in kwargs.items():
            try:
                setattr(self, key, value)
            except Exception as e:
                print(f"Error setting {key}={value} on {self.__class__.__name__}: {e}")
                # Store in __dict__ directly if setattr fails
                self.__dict__[key] = value

    def to_dict(self) -> Dict[str, Any]:
        result = {}
        for key, value in self.__dict__.items():
            if not key.startswith("_"):
                result[key] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SupabaseModel":
        return cls(**data)

    @classmethod
    def get_table_name(cls) -> str:
        return cls.__tablename__ or cls.__name__.lower()

    def __repr__(self):
        attrs = ", ".join(f"{k}={v}" for k, v in self.to_dict().items())
        return f"{self.__class__.__name__}({attrs})"


"""--------------------------------"""
"""             *QUERY*            """
"""--------------------------------"""


class SupabaseQuery(ISupabaseQuery):
    """Query builder that mimics SQLAlchemy Query for Supabase PostgREST API"""

    def __init__(self, model, auth: SupabaseAuth, session=None):
        self.model = model
        self.auth = auth
        self.session = session  # Reference to the session for object tracking
        self._filters = []
        self._limit = None
        self._offset = None

    def filter(self, condition) -> "SupabaseQuery":
        """Add filter condition - supports both callable and direct conditions"""
        # Handle different types of conditions
        if hasattr(condition, "clauses"):
            # This is likely a SQLAlchemy BooleanClauseList or our MixedAndClause
            for clause in condition.clauses:
                self._filters.append(clause)
        elif hasattr(condition, "our_clauses") and hasattr(
            condition, "sqlalchemy_clauses"
        ):
            # This is our MixedAndClause from the monkey patch
            for clause in condition.our_clauses:
                self._filters.append(clause)
            for clause in condition.sqlalchemy_clauses:
                self._filters.append(clause)
        else:
            self._filters.append(condition)
        return self

    def limit(self, limit: int) -> "SupabaseQuery":
        """Add limit to query"""
        self._limit = limit
        return self

    def offset(self, offset: int) -> "SupabaseQuery":
        """Add offset to query"""
        self._offset = offset
        return self

    def first(self) -> Optional[Any]:
        """Get first result from Supabase"""
        try:
            results = self._execute_query(limit=1)
            return results[0] if results else None
        except Exception as e:
            raise SupabaseQueryError(f"Query execution failed: {str(e)}")

    def all(self) -> List[Any]:
        """Get all results from Supabase"""
        try:
            return self._execute_query()
        except Exception as e:
            raise SupabaseQueryError(f"Query execution failed: {str(e)}")

    def count(self) -> int:
        """Get count of results"""
        try:
            results = self._execute_query()
            return len(results)
        except Exception as e:
            raise SupabaseQueryError(f"Count query failed: {str(e)}")

    def _execute_query(self, limit: Optional[int] = None) -> List[Any]:
        """Execute query against Supabase PostgREST API"""
        # Get table name - handle both SQLAlchemy and SupabaseModel
        if hasattr(self.model, "get_table_name"):
            table_name = self.model.get_table_name()
        elif hasattr(self.model, "__tablename__"):
            table_name = self.model.__tablename__
        else:
            table_name = self.model.__name__.lower()

        url = f"{self.auth.credentials.url}/rest/v1/{table_name}"
        headers = self.auth.get_headers()

        # Build query parameters
        params = self._build_query_params()
        if limit:
            params["limit"] = str(limit)
        elif self._limit:
            params["limit"] = str(self._limit)

        if self._offset:
            params["offset"] = str(self._offset)

        # Execute HTTP GET request
        response = requests.get(url, headers=headers, params=params, timeout=30)
        response.raise_for_status()

        # Convert response to model instances
        results = []
        for item in response.json():
            if hasattr(self.model, "from_dict"):
                # SupabaseModel
                instance = self.model.from_dict(item)
            else:
                # SQLAlchemy model - create instance and set attributes
                instance = self.model()
                for key, value in item.items():
                    if hasattr(instance, key):
                        setattr(instance, key, value)

            # Track the object in the session for change detection
            if self.session and instance not in self.session._tracked_objects:
                self.session._tracked_objects.append(instance)

            results.append(instance)

        return results

    def _build_query_params(self) -> Dict[str, str]:
        """Convert filters to PostgREST query parameters"""
        params = {}

        for condition in self._filters:
            if callable(condition):
                # Handle callable conditions (like and_ functions)
                filter_params = self._parse_callable_condition(condition)
                params.update(filter_params)
            else:
                # Handle direct field conditions
                filter_params = self._parse_direct_condition(condition)
                params.update(filter_params)

        return params

    def _parse_callable_condition(self, condition: Callable) -> Dict[str, str]:
        """Parse callable conditions like and_(Model.field == value)"""
        params = {}
        try:
            # Check if this is an and_ or or_ function with stored conditions
            if hasattr(condition, "_conditions"):
                for cond in condition._conditions:
                    if hasattr(cond, "to_condition_builder"):
                        builder = cond.to_condition_builder()
                        key, value = builder.to_postgrest_param()
                        params[key] = value
                    elif hasattr(cond, "to_postgrest_param"):
                        key, value = cond.to_postgrest_param()
                        params[key] = value
            elif hasattr(condition, "clauses"):
                # Handle SQLAlchemy BooleanClauseList (result of and_() function)
                for clause in condition.clauses:
                    clause_params = self._parse_direct_condition(clause)
                    params.update(clause_params)
            else:
                # Call the condition function with empty params to get the filters applied
                result = condition(params)
                if isinstance(result, dict):
                    params.update(result)
        except Exception as e:
            # If the callable condition fails, log but don't crash
            print(f"Warning: Failed to parse callable condition: {e}")
        return params

    def _parse_direct_condition(self, condition) -> Dict[str, str]:
        """Parse direct field conditions"""
        params = {}

        # Check if this is our custom FieldComparison object
        if hasattr(condition, "to_condition_builder"):
            # Handle FieldComparison objects
            builder = condition.to_condition_builder()
            key, value = builder.to_postgrest_param()
            params[key] = value
        elif hasattr(condition, "to_postgrest_param"):
            # Handle ConditionBuilder objects directly
            key, value = condition.to_postgrest_param()
            params[key] = value
        elif hasattr(condition, "__class__") and "FieldComparison" in str(
            type(condition)
        ):
            # Handle FieldComparison objects by class name (fallback)
            if hasattr(condition, "to_condition_builder"):
                builder = condition.to_condition_builder()
                key, value = builder.to_postgrest_param()
                params[key] = value
        elif (
            hasattr(condition, "left")
            and hasattr(condition, "right")
            and hasattr(condition, "operator")
        ):
            # Handle SQLAlchemy BinaryExpression objects (like Users.id == 2)
            try:
                # Get the field name from the left side (column)
                if hasattr(condition.left, "name"):
                    field_name = condition.left.name
                elif hasattr(condition.left, "key"):
                    field_name = condition.left.key
                else:
                    field_name = str(condition.left).split(".")[-1]

                # Get the operator
                operator_map = {
                    "==": "eq",
                    "=": "eq",
                    "!=": "neq",
                    "<>": "neq",
                    ">": "gt",
                    "<": "lt",
                    ">=": "gte",
                    "<=": "lte",
                }

                operator_str = str(condition.operator)
                postgrest_op = operator_map.get(operator_str, "eq")

                # Get the value from the right side
                if hasattr(condition.right, "value"):
                    value = condition.right.value
                else:
                    value = condition.right

                params[field_name] = f"{postgrest_op}.{value}"
            except Exception as e:
                print(f"Warning: Failed to parse SQLAlchemy condition: {e}")
        # Note: Unhandled condition types will be silently ignored

        return params


"""--------------------------------"""
"""            *SESSION*           """
"""--------------------------------"""


class SupabaseSession:
    """Session class that mimics SQLAlchemy Session for Supabase PostgREST API"""

    def __init__(self, credentials: SupabaseCredentials):
        self.auth = SupabaseAuth(credentials)
        self._pending_inserts: List[Any] = []
        self._pending_updates: List[Any] = []
        self._pending_deletes: List[Any] = []
        self._tracked_objects: List[Any] = []  # Track objects retrieved from DB

        if not self.auth.validate_credentials():
            raise SupabaseAuthError("Invalid Supabase credentials")

    def query(self, model) -> SupabaseQuery:
        """Create a query for the given model - mimics SQLAlchemy session.query()"""
        return SupabaseQuery(model, self.auth, session=self)

    def add(self, instance) -> None:
        """Add an instance to the session - mimics SQLAlchemy session.add()"""
        self._pending_inserts.append(instance)

    def delete(self, instance) -> None:
        """Mark an instance for deletion - mimics SQLAlchemy session.delete()"""
        self._pending_deletes.append(instance)

    def commit(self) -> None:
        """Commit all pending changes via PostgREST API - mimics SQLAlchemy session.commit()"""
        try:
            # Auto-detect changes in tracked objects and add them to pending updates
            for instance in self._tracked_objects:
                if (
                    instance not in self._pending_updates
                    and hasattr(instance, "id")
                    and instance.id
                ):
                    # Object was retrieved from DB and has an ID, so it's a candidate for update
                    # Add it to pending updates (SQLAlchemy does this automatically)
                    self._pending_updates.append(instance)

            for instance in self._pending_inserts:
                self._execute_insert(instance)

            for instance in self._pending_updates:
                self._execute_update(instance)

            for instance in self._pending_deletes:
                self._execute_delete(instance)

            self._clear_pending_operations()

        except Exception as e:
            raise SupabaseError(f"Commit failed: {str(e)}")

    def refresh(self, instance) -> None:
        """Refresh instance from database - mimics SQLAlchemy session.refresh()"""
        if not hasattr(instance, "id") or not instance.id:
            raise SupabaseError("Cannot refresh instance without ID")

        # Import here to avoid circular imports
        try:
            from utils import make_field_comparable

            # Create a field comparison for the ID
            id_field = make_field_comparable(type(instance), "id")
            fresh_instance = (
                self.query(type(instance)).filter(id_field == instance.id).first()
            )
        except:
            # Fallback to lambda approach
            fresh_instance = (
                self.query(type(instance)).filter(lambda x: x.id == instance.id).first()
            )

        if fresh_instance:
            fresh_data = (
                fresh_instance.to_dict()
                if hasattr(fresh_instance, "to_dict")
                else vars(fresh_instance)
            )
            for key, value in fresh_data.items():
                if not key.startswith("_"):
                    try:
                        setattr(instance, key, value)
                    except Exception as e:
                        print(
                            f"Error setting {key}={value} on {instance.__class__.__name__} during refresh: {e}"
                        )
                        # Store in __dict__ directly if setattr fails
                        instance.__dict__[key] = value

    def close(self) -> None:
        """Close the session - mimics SQLAlchemy session.close()"""
        self._clear_pending_operations()

    def rollback(self) -> None:
        """Rollback pending changes - mimics SQLAlchemy session.rollback()"""
        self._clear_pending_operations()

    def _execute_insert(self, instance) -> None:
        """Execute INSERT via PostgREST API"""
        # Get table name - handle both SQLAlchemy and SupabaseModel
        if hasattr(instance, "get_table_name"):
            table_name = instance.get_table_name()
        elif hasattr(instance, "__tablename__"):
            table_name = instance.__tablename__
        else:
            table_name = instance.__class__.__name__.lower()

        url = f"{self.auth.credentials.url}/rest/v1/{table_name}"
        headers = self.auth.get_headers("representation")

        data_to_send = instance.to_dict()
        # Remove None or null id field for INSERT operations
        if "id" in data_to_send and data_to_send["id"] is None:
            del data_to_send["id"]

        response = requests.post(url, json=data_to_send, headers=headers, timeout=30)

        if response.status_code >= 400:
            raise SupabaseError(
                f"Supabase API error: {response.status_code} - {response.text}"
            )
        response.raise_for_status()

        if response.text:
            returned_data = response.json()
            if isinstance(returned_data, list) and returned_data:
                for key, value in returned_data[0].items():
                    try:
                        setattr(instance, key, value)
                    except Exception as e:
                        print(
                            f"Error setting {key}={value} on {instance.__class__.__name__} during insert: {e}"
                        )
                        # Store in __dict__ directly if setattr fails
                        instance.__dict__[key] = value

    def _execute_update(self, instance) -> None:
        """Execute UPDATE via PostgREST API"""
        if not hasattr(instance, "id") or not instance.id:
            raise SupabaseError("Cannot update instance without ID")

        # Get table name - handle both SQLAlchemy and SupabaseModel
        if hasattr(instance, "get_table_name"):
            table_name = instance.get_table_name()
        elif hasattr(instance, "__tablename__"):
            table_name = instance.__tablename__
        else:
            table_name = instance.__class__.__name__.lower()

        url = f"{self.auth.credentials.url}/rest/v1/{table_name}?id=eq.{instance.id}"
        headers = self.auth.get_headers()

        response = requests.patch(
            url, json=instance.to_dict(), headers=headers, timeout=30
        )
        response.raise_for_status()

    def _execute_delete(self, instance) -> None:
        """Execute DELETE via PostgREST API"""
        if not hasattr(instance, "id") or not instance.id:
            raise SupabaseError("Cannot delete instance without ID")

        # Get table name - handle both SQLAlchemy and SupabaseModel
        if hasattr(instance, "get_table_name"):
            table_name = instance.get_table_name()
        elif hasattr(instance, "__tablename__"):
            table_name = instance.__tablename__
        else:
            table_name = instance.__class__.__name__.lower()

        url = f"{self.auth.credentials.url}/rest/v1/{table_name}?id=eq.{instance.id}"
        headers = self.auth.get_headers()

        response = requests.delete(url, headers=headers, timeout=30)
        response.raise_for_status()

    def _clear_pending_operations(self) -> None:
        """Clear all pending operations"""
        self._pending_inserts.clear()
        self._pending_updates.clear()
        self._pending_deletes.clear()
        self._tracked_objects.clear()


class SupabaseSessionMaker:
    """Factory for creating Supabase sessions - mimics SQLAlchemy's sessionmaker"""

    def __init__(self, credentials: SupabaseCredentials):
        self.credentials = credentials

    def __call__(self) -> SupabaseSession:
        """Create a new Supabase session instance"""
        return SupabaseSession(self.credentials)
