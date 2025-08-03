from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Tuple
import json
import sqlite3
import hashlib
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import deque
import pickle
import os

@dataclass
class MemoryEntry:
    """Data structure for memory entries"""
    id: str
    content: str
    metadata: Dict[str, Any]
    timestamp: datetime
    memory_type: str
    importance: float
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        result = asdict(self)
        result['timestamp'] = self.timestamp.isoformat()
        if self.last_accessed:
            result['last_accessed'] = self.last_accessed.isoformat()
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryEntry':
        """Create from dictionary"""
        data['timestamp'] = datetime.fromisoformat(data['timestamp'])
        if data.get('last_accessed'):
            data['last_accessed'] = datetime.fromisoformat(data['last_accessed'])
        return cls(**data)

class BaseMemory(ABC):
    """Base class for all memory implementations"""
    
    @abstractmethod
    def store(self, content: str, metadata: Dict[str, Any], memory_type: str = "episodic") -> str:
        """Store a memory entry"""
        pass
    
    @abstractmethod
    def retrieve(self, query: str, k: int = 5) -> List[MemoryEntry]:
        """Retrieve relevant memories"""
        pass
    
    @abstractmethod
    def update(self, memory_id: str, content: str = None, metadata: Dict[str, Any] = None) -> bool:
        """Update an existing memory"""
        pass
    
    @abstractmethod
    def delete(self, memory_id: str) -> bool:
        """Delete a memory entry"""
        pass
    
    def _generate_id(self, content: str) -> str:
        """Generate unique ID for memory entry"""
        return hashlib.md5(f"{content}{datetime.now()}".encode()).hexdigest()[:16]

class ShortTermMemory(BaseMemory):
    """Working memory for current conversation context"""
    
    def __init__(self, max_size: int = 50):
        self.max_size = max_size
        self.memories: deque = deque(maxlen=max_size)
        self.memory_index: Dict[str, MemoryEntry] = {}
    
    def store(self, content: str, metadata: Dict[str, Any], memory_type: str = "working") -> str:
        """Store in short-term memory"""
        memory_id = self._generate_id(content)
        
        memory_entry = MemoryEntry(
            id=memory_id,
            content=content,
            metadata=metadata,
            timestamp=datetime.now(),
            memory_type=memory_type,
            importance=metadata.get("importance", 0.5)
        )
        
        # Remove oldest if at capacity
        if len(self.memories) >= self.max_size:
            old_memory = self.memories.popleft()
            if old_memory.id in self.memory_index:
                del self.memory_index[old_memory.id]
        
        self.memories.append(memory_entry)
        self.memory_index[memory_id] = memory_entry
        
        return memory_id
    
    def retrieve(self, query: str, k: int = 5) -> List[MemoryEntry]:
        """Retrieve from short-term memory based on recency and relevance"""
        memories = list(self.memories)
        
        if not memories:
            return []
        
        # Simple relevance scoring (keyword matching)
        scored_memories = []
        query_words = set(query.lower().split())
        
        for memory in memories:
            content_words = set(memory.content.lower().split())
            relevance = len(query_words.intersection(content_words)) / max(len(query_words), 1)
            
            # Combine relevance with recency and importance
            time_decay = self._calculate_time_decay(memory.timestamp)
            score = relevance * 0.5 + time_decay * 0.3 + memory.importance * 0.2
            
            scored_memories.append((score, memory))
        
        # Sort by score and return top k
        scored_memories.sort(key=lambda x: x[0], reverse=True)
        
        # Update access patterns
        result_memories = []
        for _, memory in scored_memories[:k]:
            memory.access_count += 1
            memory.last_accessed = datetime.now()
            result_memories.append(memory)
        
        return result_memories
    
    def update(self, memory_id: str, content: str = None, metadata: Dict[str, Any] = None) -> bool:
        """Update short-term memory"""
        if memory_id not in self.memory_index:
            return False
        
        memory = self.memory_index[memory_id]
        
        if content:
            memory.content = content
        if metadata:
            memory.metadata.update(metadata)
        
        memory.access_count += 1
        memory.last_accessed = datetime.now()
        
        return True
    
    def delete(self, memory_id: str) -> bool:
        """Delete from short-term memory"""
        if memory_id not in self.memory_index:
            return False
        
        memory = self.memory_index[memory_id]
        self.memories.remove(memory)
        del self.memory_index[memory_id]
        
        return True
    
    def _calculate_time_decay(self, timestamp: datetime) -> float:
        """Calculate time decay factor (1.0 = recent, 0.0 = old)"""
        now = datetime.now()
        diff = (now - timestamp).total_seconds()
        max_age = 3600  # 1 hour
        return max(0, 1 - (diff / max_age))
    
    def get_conversation_summary(self) -> str:
        """Get summary of current conversation"""
        if not self.memories:
            return "No conversation history"
        
        recent_memories = list(self.memories)[-10:]  # Last 10 entries
        summary_parts = [memory.content for memory in recent_memories]
        
        return " | ".join(summary_parts)
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get statistics about short-term memory"""
        return {
            "total_memories": len(self.memories),
            "capacity": self.max_size,
            "utilization": len(self.memories) / self.max_size,
            "avg_importance": sum(m.importance for m in self.memories) / max(len(self.memories), 1),
            "oldest_memory": min(self.memories, key=lambda m: m.timestamp).timestamp.isoformat() if self.memories else None
        }

class LongTermMemory(BaseMemory):
    """Persistent memory stored in SQLite database"""
    
    def __init__(self, db_path: str = "agent_memory.db"):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                metadata TEXT,
                timestamp TEXT,
                memory_type TEXT,
                importance REAL,
                access_count INTEGER DEFAULT 0,
                last_accessed TEXT
            )
        ''')
        
        # Create indexes for faster searches
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_memory_type ON memories(memory_type)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON memories(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_importance ON memories(importance)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_content_fts ON memories(content)')
        
        conn.commit()
        conn.close()
    
    def store(self, content: str, metadata: Dict[str, Any], memory_type: str = "episodic") -> str:
        """Store in long-term memory"""
        memory_id = self._generate_id(content)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO memories 
            (id, content, metadata, timestamp, memory_type, importance)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            memory_id,
            content,
            json.dumps(metadata),
            datetime.now().isoformat(),
            memory_type,
            metadata.get("importance", 0.5)
        ))
        
        conn.commit()
        conn.close()
        
        return memory_id
    
    def retrieve(self, query: str, k: int = 5, memory_type: str = None) -> List[MemoryEntry]:
        """Retrieve from long-term memory with text search"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Build query with optional memory type filter
        sql_query = '''
            SELECT id, content, metadata, timestamp, memory_type, importance, access_count, last_accessed
            FROM memories
            WHERE content LIKE ?
        '''
        params = [f'%{query}%']
        
        if memory_type:
            sql_query += ' AND memory_type = ?'
            params.append(memory_type)
        
        sql_query += ' ORDER BY importance DESC, timestamp DESC LIMIT ?'
        params.append(k * 2)  # Get more to filter and score
        
        cursor.execute(sql_query, params)
        results = cursor.fetchall()
        
        # Convert to MemoryEntry objects
        memories = []
        for row in results:
            memory = MemoryEntry(
                id=row[0],
                content=row[1],
                metadata=json.loads(row[2]),
                timestamp=datetime.fromisoformat(row[3]),
                memory_type=row[4],
                importance=row[5],
                access_count=row[6],
                last_accessed=datetime.fromisoformat(row[7]) if row[7] else None
            )
            memories.append(memory)
        
        # Update access counts for retrieved memories
        memory_ids = [memory.id for memory in memories[:k]]
        if memory_ids:
            placeholders = ','.join('?' * len(memory_ids))
            cursor.execute(f'''
                UPDATE memories 
                SET access_count = access_count + 1, last_accessed = ?
                WHERE id IN ({placeholders})
            ''', [datetime.now().isoformat()] + memory_ids)
            conn.commit()
        
        conn.close()
        
        # Score and return top k
        scored_memories = self._score_memories(memories, query)
        return scored_memories[:k]
    
    def update(self, memory_id: str, content: str = None, metadata: Dict[str, Any] = None) -> bool:
        """Update long-term memory"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # First, get current memory
        cursor.execute('SELECT content, metadata FROM memories WHERE id = ?', (memory_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return False
        
        # Update fields
        new_content = content if content else result[0]
        current_metadata = json.loads(result[1])
        if metadata:
            current_metadata.update(metadata)
        
        cursor.execute('''
            UPDATE memories 
            SET content = ?, metadata = ?, access_count = access_count + 1, last_accessed = ?
            WHERE id = ?
        ''', (new_content, json.dumps(current_metadata), datetime.now().isoformat(), memory_id))
        
        conn.commit()
        conn.close()
        
        return True
    
    def delete(self, memory_id: str) -> bool:
        """Delete from long-term memory"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM memories WHERE id = ?', (memory_id,))
        deleted = cursor.rowcount > 0
        
        conn.commit()
        conn.close()
        
        return deleted
    
    def _score_memories(self, memories: List[MemoryEntry], query: str) -> List[MemoryEntry]:
        """Score memories based on relevance to query"""
        query_words = set(query.lower().split())
        scored_memories = []
        
        for memory in memories:
            content_words = set(memory.content.lower().split())
            relevance = len(query_words.intersection(content_words)) / max(len(query_words), 1)
            
            # Combine multiple factors
            importance_score = memory.importance
            recency_score = self._calculate_recency_score(memory.timestamp)
            access_score = min(memory.access_count / 10.0, 1.0)  # Normalize access count
            
            total_score = (relevance * 0.4 + importance_score * 0.3 + 
                          recency_score * 0.2 + access_score * 0.1)
            
            scored_memories.append((total_score, memory))
        
        scored_memories.sort(key=lambda x: x[0], reverse=True)
        return [memory for _, memory in scored_memories]
    
    def _calculate_recency_score(self, timestamp: datetime) -> float:
        """Calculate recency score (1.0 = recent, 0.0 = old)"""
        now = datetime.now()
        diff = (now - timestamp).days
        return max(0, 1 - (diff / 365))  # Decay over a year
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get statistics about long-term memory"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Basic stats
        cursor.execute('SELECT COUNT(*) FROM memories')
        total_count = cursor.fetchone()[0]
        
        # Memory type distribution
        cursor.execute('SELECT memory_type, COUNT(*) FROM memories GROUP BY memory_type')
        type_distribution = dict(cursor.fetchall())
        
        # Importance distribution
        cursor.execute('SELECT AVG(importance), MIN(importance), MAX(importance) FROM memories')
        importance_stats = cursor.fetchone()
        
        # Recent activity
        one_week_ago = (datetime.now() - timedelta(days=7)).isoformat()
        cursor.execute('SELECT COUNT(*) FROM memories WHERE timestamp > ?', (one_week_ago,))
        recent_memories = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            "total_memories": total_count,
            "memory_types": type_distribution,
            "importance": {
                "average": importance_stats[0] or 0,
                "min": importance_stats[1] or 0,
                "max": importance_stats[2] or 0
            },
            "recent_activity": recent_memories
        }

class SemanticMemory(BaseMemory):
    """Simple semantic memory using text similarity"""
    
    def __init__(self, storage_path: str = "semantic_memory.json"):
        self.storage_path = storage_path
        self.memories: Dict[str, MemoryEntry] = {}
        self._load_memories()
    
    def _load_memories(self):
        """Load memories from file"""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r') as f:
                    data = json.load(f)
                    for memory_data in data:
                        memory = MemoryEntry.from_dict(memory_data)
                        self.memories[memory.id] = memory
            except Exception as e:
                print(f"Error loading semantic memories: {e}")
    
    def _save_memories(self):
        """Save memories to file"""
        try:
            with open(self.storage_path, 'w') as f:
                memory_data = [memory.to_dict() for memory in self.memories.values()]
                json.dump(memory_data, f, indent=2)
        except Exception as e:
            print(f"Error saving semantic memories: {e}")
    
    def store(self, content: str, metadata: Dict[str, Any], memory_type: str = "semantic") -> str:
        """Store semantic memory"""
        memory_id = self._generate_id(content)
        
        memory_entry = MemoryEntry(
            id=memory_id,
            content=content,
            metadata=metadata,
            timestamp=datetime.now(),
            memory_type=memory_type,
            importance=metadata.get("importance", 0.5)
        )
        
        self.memories[memory_id] = memory_entry
        self._save_memories()
        
        return memory_id
    
    def retrieve(self, query: str, k: int = 5) -> List[MemoryEntry]:
        """Retrieve using simple text similarity"""
        if not self.memories:
            return []
        
        scored_memories = []
        query_words = set(query.lower().split())
        
        for memory in self.memories.values():
            content_words = set(memory.content.lower().split())
            
            # Calculate Jaccard similarity
            intersection = query_words.intersection(content_words)
            union = query_words.union(content_words)
            similarity = len(intersection) / len(union) if union else 0
            
            # Combine with importance and recency
            recency = self._calculate_recency_factor(memory.timestamp)
            score = similarity * 0.6 + memory.importance * 0.3 + recency * 0.1
            
            scored_memories.append((score, memory))
        
        # Sort and return top k
        scored_memories.sort(key=lambda x: x[0], reverse=True)
        
        result_memories = []
        for _, memory in scored_memories[:k]:
            memory.access_count += 1
            memory.last_accessed = datetime.now()
            result_memories.append(memory)
        
        self._save_memories()
        return result_memories
    
    def update(self, memory_id: str, content: str = None, metadata: Dict[str, Any] = None) -> bool:
        """Update semantic memory"""
        if memory_id not in self.memories:
            return False
        
        memory = self.memories[memory_id]
        
        if content:
            memory.content = content
        if metadata:
            memory.metadata.update(metadata)
        
        memory.access_count += 1
        memory.last_accessed = datetime.now()
        
        self._save_memories()
        return True
    
    def delete(self, memory_id: str) -> bool:
        """Delete semantic memory"""
        if memory_id not in self.memories:
            return False
        
        del self.memories[memory_id]
        self._save_memories()
        return True
    
    def _calculate_recency_factor(self, timestamp: datetime) -> float:
        """Calculate recency factor"""
        now = datetime.now()
        diff = (now - timestamp).days
        return max(0, 1 - (diff / 30))  # Decay over a month

class HybridMemorySystem:
    """Comprehensive memory system combining multiple memory types"""
    
    def __init__(self, db_path: str = "agent_memory.db"):
        self.short_term = ShortTermMemory(max_size=50)
        self.long_term = LongTermMemory(db_path)
        self.semantic = SemanticMemory("semantic_memory.json")
        
        # Memory management settings
        self.consolidation_threshold = 3  # Access count threshold
        self.importance_threshold = 0.7   # Importance threshold for immediate long-term storage
        self.consolidation_interval = 1800  # 30 minutes
        self.last_consolidation = datetime.now()
    
    def store_memory(self, content: str, metadata: Dict[str, Any], memory_type: str = "episodic") -> str:
        """Store memory in appropriate system(s)"""
        importance = metadata.get("importance", 0.5)
        
        # Always store in short-term memory
        short_term_id = self.short_term.store(content, metadata, memory_type)
        
        # Store important memories in long-term immediately
        if importance >= self.importance_threshold:
            long_term_id = self.long_term.store(content, metadata, memory_type)
            
            # Also store semantic memories in semantic system
            if memory_type in ["semantic", "procedural"]:
                self.semantic.store(content, metadata, memory_type)
            
            return long_term_id
        
        return short_term_id
    
    def retrieve_memory(self, query: str, k: int = 5, memory_types: List[str] = None) -> List[MemoryEntry]:
        """Retrieve from all memory systems and merge results"""
        all_memories = []
        
        # Get from short-term memory
        short_term_memories = self.short_term.retrieve(query, k//2)
        all_memories.extend(short_term_memories)
        
        # Get from long-term memory
        if memory_types:
            for memory_type in memory_types:
                long_term_memories = self.long_term.retrieve(query, k//2, memory_type)
                all_memories.extend(long_term_memories)
        else:
            long_term_memories = self.long_term.retrieve(query, k//2)
            all_memories.extend(long_term_memories)
        
        # Get from semantic memory
        semantic_memories = self.semantic.retrieve(query, k//2)
        all_memories.extend(semantic_memories)
        
        # Remove duplicates and score
        unique_memories = {memory.id: memory for memory in all_memories}
        scored_memories = self._score_hybrid_memories(list(unique_memories.values()), query)
        
        return scored_memories[:k]
    
    def consolidate_memories(self) -> int:
        """Consolidate important short-term memories to long-term storage"""
        current_time = datetime.now()
        
        if (current_time - self.last_consolidation).seconds < self.consolidation_interval:
            return 0
        
        # Find memories to consolidate
        consolidation_candidates = []
        
        for memory in self.short_term.memories:
            if (memory.access_count >= self.consolidation_threshold or 
                memory.importance >= self.importance_threshold):
                consolidation_candidates.append(memory)
        
        # Move to long-term storage
        consolidated_count = 0
        for memory in consolidation_candidates:
            self.long_term.store(memory.content, memory.metadata, memory.memory_type)
            
            # Also store in semantic memory if appropriate
            if memory.memory_type in ["semantic", "procedural"]:
                self.semantic.store(memory.content, memory.metadata, memory.memory_type)
            
            consolidated_count += 1
        
        self.last_consolidation = current_time
        return consolidated_count
    
    def _score_hybrid_memories(self, memories: List[MemoryEntry], query: str) -> List[MemoryEntry]:
        """Score memories from hybrid system"""
        query_words = set(query.lower().split())
        scored_memories = []
        
        for memory in memories:
            content_words = set(memory.content.lower().split())
            relevance = len(query_words.intersection(content_words)) / max(len(query_words), 1)
            
            # Memory type weights
            type_weights = {
                "working": 0.9,    # Current context is most important
                "episodic": 0.7,   # Past experiences
                "semantic": 0.8,   # Factual knowledge
                "procedural": 0.6  # How-to knowledge
            }
            type_weight = type_weights.get(memory.memory_type, 0.5)
            
            # Recency and access bonuses
            recency_bonus = self._calculate_recency_bonus(memory.timestamp)
            access_bonus = min(memory.access_count / 10.0, 0.3)
            
            total_score = (relevance * 0.4 + memory.importance * 0.3 + 
                          type_weight * 0.2 + recency_bonus * 0.05 + access_bonus * 0.05)
            
            scored_memories.append((total_score, memory))
        
        scored_memories.sort(key=lambda x: x[0], reverse=True)
        return [memory for _, memory in scored_memories]
    
    def _calculate_recency_bonus(self, timestamp: datetime) -> float:
        """Calculate recency bonus"""
        now = datetime.now()
        diff = (now - timestamp).total_seconds()
        
        # Different decay rates for different time periods
        if diff < 3600:  # Last hour
            return 1.0
        elif diff < 86400:  # Last day
            return 0.7
        elif diff < 604800:  # Last week
            return 0.4
        else:
            return 0.1
    
    def get_comprehensive_stats(self) -> Dict[str, Any]:
        """Get comprehensive statistics about all memory systems"""
        return {
            "short_term": self.short_term.get_memory_stats(),
            "long_term": self.long_term.get_memory_stats(),
            "semantic": {
                "total_memories": len(self.semantic.memories),
                "avg_importance": sum(m.importance for m in self.semantic.memories.values()) / max(len(self.semantic.memories), 1)
            },
            "system": {
                "last_consolidation": self.last_consolidation.isoformat(),
                "consolidation_threshold": self.consolidation_threshold,
                "importance_threshold": self.importance_threshold
            }
        }
    
    def clear_all_memories(self):
        """Clear all memories (use with caution!)"""
        # Clear short-term
        self.short_term.memories.clear()
        self.short_term.memory_index.clear()
        
        # Clear semantic
        self.semantic.memories.clear()
        self.semantic._save_memories()
        
        # Clear long-term (recreate database)
        if os.path.exists(self.long_term.db_path):
            os.remove(self.long_term.db_path)
        self.long_term._init_database()

# Example usage and testing
if __name__ == "__main__":
    print("=== Memory Management System Test ===")
    
    # Create hybrid memory system
    memory_system = HybridMemorySystem("test_memory.db")
    
    print("1. Storing various types of memories")
    
    # Store different types of memories
    memories_to_store = [
        ("User asked about Python programming", {"importance": 0.8, "user_id": "user123"}, "episodic"),
        ("Python is a programming language", {"importance": 0.9, "category": "knowledge"}, "semantic"),
        ("How to install Python: download from python.org", {"importance": 0.7, "category": "procedure"}, "procedural"),
        ("User seems interested in AI topics", {"importance": 0.6, "user_id": "user123"}, "episodic"),
        ("Machine learning requires data preprocessing", {"importance": 0.8, "category": "knowledge"}, "semantic")
    ]
    
    stored_ids = []
    for content, metadata, mem_type in memories_to_store:
        memory_id = memory_system.store_memory(content, metadata, mem_type)
        stored_ids.append(memory_id)
        print(f"  Stored: {content[:50]}... (ID: {memory_id[:8]})")
    
    print(f"\nStored {len(stored_ids)} memories")
    
    print("\n2. Testing memory retrieval")
    
    # Test queries
    test_queries = [
        "Python programming",
        "machine learning",
        "user preferences",
        "installation procedure",
        "AI topics"
    ]
    
    for query in test_queries:
        print(f"\nQuery: '{query}'")
        results = memory_system.retrieve_memory(query, k=3)
        
        for i, memory in enumerate(results):
            print(f"  {i+1}. [{memory.memory_type}] {memory.content[:60]}...")
            print(f"      Importance: {memory.importance:.2f}, Access: {memory.access_count}")
    
    print("\n3. Memory consolidation test")
    
    # Access some memories multiple times to trigger consolidation
    for _ in range(3):
        memory_system.retrieve_memory("Python programming", k=2)
    
    consolidated = memory_system.consolidate_memories()
    print(f"Consolidated {consolidated} memories to long-term storage")
    
    print("\n4. Memory system statistics")
    stats = memory_system.get_comprehensive_stats()
    
    print("Short-term memory:")
    st_stats = stats["short_term"]
    print(f"  Memories: {st_stats['total_memories']}/{st_stats['capacity']}")
    print(f"  Utilization: {st_stats['utilization']:.1%}")
    print(f"  Avg importance: {st_stats['avg_importance']:.2f}")
    
    print("\nLong-term memory:")
    lt_stats = stats["long_term"]
    print(f"  Total memories: {lt_stats['total_memories']}")
    print(f"  Memory types: {lt_stats['memory_types']}")
    print(f"  Avg importance: {lt_stats['importance']['average']:.2f}")
    
    print("\nSemantic memory:")
    sem_stats = stats["semantic"]
    print(f"  Total memories: {sem_stats['total_memories']}")
    print(f"  Avg importance: {sem_stats['avg_importance']:.2f}")
    
    print("\n5. Testing memory updates")
    
    if stored_ids:
        first_id = stored_ids[0]
        updated = memory_system.long_term.update(
            first_id, 
            metadata={"updated": True, "update_time": datetime.now().isoformat()}
        )
        print(f"Updated memory {first_id[:8]}: {updated}")
    
    print("\n=== Memory Management Test Complete ===")
    
    # Clean up test files
    import os
    for file in ["test_memory.db", "semantic_memory.json"]:
        if os.path.exists(file):
            os.remove(file)
            print(f"Cleaned up {file}")
