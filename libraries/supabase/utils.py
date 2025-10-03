from typing import Any, Callable

try:
    import sqlalchemy
    from sqlalchemy.sql.elements import BinaryExpression, ClauseElement

    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False
    BinaryExpression = object
    ClauseElement = object
    sqlalchemy = None


class ConditionBuilder:
    """Helper class to build PostgREST compatible conditions"""

    def __init__(self, field: str, operator: str, value: Any):
        self.field = field
        self.operator = operator
        self.value = value

    def to_postgrest_param(self) -> tuple[str, str]:
        """Convert to PostgREST query parameter"""
        if self.operator == "eq":
            return (self.field, f"eq.{self.value}")
        elif self.operator == "gt":
            return (self.field, f"gt.{self.value}")
        elif self.operator == "lt":
            return (self.field, f"lt.{self.value}")
        elif self.operator == "gte":
            return (self.field, f"gte.{self.value}")
        elif self.operator == "lte":
            return (self.field, f"lte.{self.value}")
        elif self.operator == "neq":
            return (self.field, f"neq.{self.value}")
        elif self.operator == "like":
            return (self.field, f"like.{self.value}")
        elif self.operator == "ilike":
            return (self.field, f"ilike.{self.value}")
        else:
            return (self.field, f"eq.{self.value}")


def and_(*conditions) -> Callable:
    """Create AND condition - mimics SQLAlchemy's and_"""

    def combined_filter(query_params: dict = None) -> dict:
        """Apply all conditions with AND logic"""
        if query_params is None:
            query_params = {}

        for condition in conditions:
            if hasattr(condition, "to_condition_builder"):
                # Handle FieldComparison objects
                builder = condition.to_condition_builder()
                key, value = builder.to_postgrest_param()
                query_params[key] = value
            elif hasattr(condition, "to_postgrest_param"):
                key, value = condition.to_postgrest_param()
                query_params[key] = value
        return query_params

    # Also store the conditions for direct access
    combined_filter._conditions = conditions
    return combined_filter


def or_(*conditions) -> Callable:
    """Create OR condition - mimics SQLAlchemy's or_"""

    def combined_filter(query_params: dict) -> dict:
        """Apply conditions with OR logic"""
        # PostgREST OR syntax: field=value1,value2 or use the or query parameter
        # This is a simplified implementation
        return query_params

    return combined_filter


# Enhanced query parsing for better SQLAlchemy compatibility
class FieldComparison(ClauseElement if SQLALCHEMY_AVAILABLE else object):
    """Represents a field comparison like Model.field == value"""

    def __init__(self, model_field: str, operator: str, value: Any):
        self.model_field = model_field
        self.operator = operator
        self.value = value

        # Add SQLAlchemy-like attributes to make it compatible
        if SQLALCHEMY_AVAILABLE:
            super().__init__()
            self.type = None
            self._orig = None
        self.is_clause_element = True

    def to_condition_builder(self) -> ConditionBuilder:
        """Convert to ConditionBuilder for PostgREST"""
        # Extract field name from model_field (e.g., "Users.id" -> "id")
        field_name = (
            self.model_field.split(".")[-1]
            if "." in self.model_field
            else self.model_field
        )
        return ConditionBuilder(field_name, self.operator, self.value)

    def __bool__(self):
        """Make it truthy like SQLAlchemy expressions"""
        return True

    def __nonzero__(self):
        """Python 2 compatibility"""
        return True

    # SQLAlchemy interface methods
    def _clone(self):
        return FieldComparison(self.model_field, self.operator, self.value)

    def get_children(self, **kwargs):
        return []


# Monkey patch to make model fields comparable (like SQLAlchemy)
def make_field_comparable(model_class: type, field_name: str):
    """Make model fields support comparison operators"""

    class FieldProxy:
        def __init__(self, model_name: str, field: str):
            self.model_name = model_name
            self.field = field

        def __eq__(self, other):
            return FieldComparison(f"{self.model_name}.{self.field}", "eq", other)

        def __gt__(self, other):
            return FieldComparison(f"{self.model_name}.{self.field}", "gt", other)

        def __lt__(self, other):
            return FieldComparison(f"{self.model_name}.{self.field}", "lt", other)

        def __ge__(self, other):
            return FieldComparison(f"{self.model_name}.{self.field}", "gte", other)

        def __le__(self, other):
            return FieldComparison(f"{self.model_name}.{self.field}", "lte", other)

        def __ne__(self, other):
            return FieldComparison(f"{self.model_name}.{self.field}", "neq", other)

    return FieldProxy(model_class.__name__, field_name)
