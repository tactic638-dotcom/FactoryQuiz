from uuid import UUID


class EntityNotFound(LookupError):
    def __init__(self, entity_id: UUID):
        super().__init__(f"Entity {entity_id} was not found")
        self.entity_id = entity_id


class EntityConflict(ValueError):
    pass


class InvalidEntity(ValueError):
    pass
