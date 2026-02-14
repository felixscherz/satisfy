class Resource:
    def __init__(self, id: str, limit: float):
        """Initialize a resource with a capacity limit.

        Args:
            id: Unique identifier for this resource (e.g., 'cpu', 'ram')
            limit: Total available amount. Users can adjust this value before solving.
        """
        self.id = id
        self.limit = limit
