"""Market Structure Graph implementation for analyzing price structure relationships."""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple, Set
from dataclasses import dataclass
from datetime import datetime
import heapq
from collections import defaultdict

from .market_structure import StructurePoint, StructureType
from loguru import logger


@dataclass
class MSGraphNode:
    """Market Structure Graph Node."""
    timestamp: str
    price: float
    structure_type: StructureType
    index: int = 0
    
    def __hash__(self):
        return hash(self.timestamp)
    
    def __eq__(self, other):
        return isinstance(other, MSGraphNode) and self.timestamp == other.timestamp


@dataclass
class MSGraphEdge:
    """Market Structure Graph Edge."""
    to_node: int
    weight: float
    
    def __lt__(self, other):
        return self.weight < other.weight


class MarketStructureGraph:
    """
    Market Structure Graph for analyzing relationships between structure points.
    
    This class builds a weighted graph of market structure points (swing highs/lows,
    BOS, CHoCH, etc.) and provides methods to analyze structural relationships.
    """
    
    # Weight factors for different structure types
    BOS_WEIGHT_FACTOR = 0.8
    CHOCH_WEIGHT_FACTOR = 1.2
    TIME_DIFF_PENALTY = 0.0001
    ZONE_INFLUENCE_RADIUS = 3
    NODE_PROXIMITY_WEIGHT = 0.5
    SWING_HIGH_WEIGHT_FACTOR = 1.0
    SWING_LOW_WEIGHT_FACTOR = 1.0
    
    def __init__(self):
        """Initialize the market structure graph."""
        self.nodes: List[MSGraphNode] = []
        self.adj_list: List[List[MSGraphEdge]] = []
        self.timestamp_to_index: Dict[str, int] = {}
        self.main_path_timestamps: Set[str] = set()
        self._timestamp_cache: Dict[str, float] = {}
    
    def build(self, structure_points: List[StructurePoint]) -> None:
        """
        Build the graph from structure points.
        
        Args:
            structure_points: List of structure points to build graph from
        """
        logger.debug(f"Building market structure graph with {len(structure_points)} points")
        
        # Clear existing data
        self.clear()
        
        # Remove duplicate timestamps
        seen_timestamps = set()
        unique_points = []
        
        for point in structure_points:
            if point.timestamp not in seen_timestamps:
                unique_points.append(point)
                seen_timestamps.add(point.timestamp)
        
        # Create nodes
        for i, point in enumerate(unique_points):
            node = MSGraphNode(
                timestamp=point.timestamp,
                price=point.price,
                structure_type=point.structure_type,
                index=i
            )
            
            self.nodes.append(node)
            self.timestamp_to_index[point.timestamp] = i
        
        # Initialize adjacency list
        self.adj_list = [[] for _ in range(len(self.nodes))]
        
        # Build edges between nodes
        self._build_edges()
        
        # Compute main structural path
        if self.nodes:
            self._compute_main_path()
        
        logger.debug(f"Built graph with {len(self.nodes)} nodes and {sum(len(edges) for edges in self.adj_list)} edges")
    
    def _build_edges(self) -> None:
        """Build weighted edges between all nodes."""
        for i in range(len(self.nodes)):
            for j in range(i + 1, len(self.nodes)):
                weight = self._calculate_edge_weight(self.nodes[i], self.nodes[j])
                
                # Add bidirectional edges
                self.adj_list[i].append(MSGraphEdge(j, weight))
                self.adj_list[j].append(MSGraphEdge(i, weight))
    
    def _calculate_edge_weight(self, node1: MSGraphNode, node2: MSGraphNode) -> float:
        """
        Calculate weight between two nodes.
        
        Args:
            node1: First node
            node2: Second node
            
        Returns:
            Edge weight
        """
        # Base weight is price difference
        base_weight = abs(node2.price - node1.price)
        
        # Apply structure type multipliers
        structure_multiplier = self._get_structure_multiplier(node2.structure_type)
        base_weight *= structure_multiplier
        
        # Add time penalty
        time_penalty = self._calculate_time_penalty(node1.timestamp, node2.timestamp)
        base_weight += time_penalty
        
        return base_weight
    
    def _get_structure_multiplier(self, structure_type: StructureType) -> float:
        """Get weight multiplier for structure type."""
        multipliers = {
            StructureType.BOS: self.BOS_WEIGHT_FACTOR,
            StructureType.CHOCH: self.CHOCH_WEIGHT_FACTOR,
            StructureType.SWING_HIGH: self.SWING_HIGH_WEIGHT_FACTOR,
            StructureType.SWING_LOW: self.SWING_LOW_WEIGHT_FACTOR,
            StructureType.TRENDLINE_BREAK: 1.0,
        }
        return multipliers.get(structure_type, 1.0)
    
    def _calculate_time_penalty(self, timestamp1: str, timestamp2: str) -> float:
        """Calculate time-based penalty for edge weight."""
        try:
            time1 = self._parse_timestamp(timestamp1)
            time2 = self._parse_timestamp(timestamp2)
            time_diff = abs(time2 - time1)
            return time_diff * self.TIME_DIFF_PENALTY
        except Exception:
            return 0.0
    
    def _parse_timestamp(self, timestamp: str) -> float:
        """Parse timestamp to epoch time with caching."""
        if timestamp in self._timestamp_cache:
            return self._timestamp_cache[timestamp]
        
        try:
            # Try ISO format first
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            epoch = dt.timestamp()
        except ValueError:
            try:
                # Try common formats
                for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y %H:%M:%S']:
                    try:
                        dt = datetime.strptime(timestamp, fmt)
                        epoch = dt.timestamp()
                        break
                    except ValueError:
                        continue
                else:
                    logger.warning(f"Failed to parse timestamp: {timestamp}")
                    epoch = 0.0
            except Exception:
                epoch = 0.0
        
        self._timestamp_cache[timestamp] = epoch
        return epoch
    
    def _compute_main_path(self) -> None:
        """Compute the main structural path using shortest path algorithm."""
        if len(self.nodes) < 2:
            return
        
        # Find path from earliest to latest timestamp
        start_idx = 0
        end_idx = len(self.nodes) - 1
        
        # Sort nodes by timestamp to find start and end
        sorted_indices = sorted(range(len(self.nodes)), 
                              key=lambda i: self._parse_timestamp(self.nodes[i].timestamp))
        
        start_idx = sorted_indices[0]
        end_idx = sorted_indices[-1]
        
        # Compute shortest path
        path = self._dijkstra_shortest_path(start_idx, end_idx)
        
        # Store main path timestamps
        self.main_path_timestamps = {self.nodes[i].timestamp for i in path}
    
    def _dijkstra_shortest_path(self, start: int, end: int) -> List[int]:
        """
        Find shortest path using Dijkstra's algorithm.
        
        Args:
            start: Start node index
            end: End node index
            
        Returns:
            List of node indices forming the shortest path
        """
        if start == end:
            return [start]
        
        # Initialize distances and previous nodes
        distances = [float('inf')] * len(self.nodes)
        previous = [-1] * len(self.nodes)
        distances[start] = 0.0
        
        # Priority queue: (distance, node_index)
        pq = [(0.0, start)]
        visited = set()
        
        while pq:
            current_dist, current = heapq.heappop(pq)
            
            if current in visited:
                continue
            
            visited.add(current)
            
            if current == end:
                break
            
            # Check all neighbors
            for edge in self.adj_list[current]:
                neighbor = edge.to_node
                new_dist = current_dist + edge.weight
                
                if new_dist < distances[neighbor]:
                    distances[neighbor] = new_dist
                    previous[neighbor] = current
                    heapq.heappush(pq, (new_dist, neighbor))
        
        # Reconstruct path
        path = []
        current = end
        
        while current != -1:
            path.append(current)
            current = previous[current]
        
        path.reverse()
        
        # Return empty list if no path found
        if path[0] != start:
            return []
        
        return path
    
    def get_shortest_path(self, from_timestamp: str, to_timestamp: str) -> List[MSGraphNode]:
        """
        Get shortest path between two timestamps.
        
        Args:
            from_timestamp: Starting timestamp
            to_timestamp: Ending timestamp
            
        Returns:
            List of nodes forming the shortest path
        """
        if from_timestamp not in self.timestamp_to_index or to_timestamp not in self.timestamp_to_index:
            return []
        
        start_idx = self.timestamp_to_index[from_timestamp]
        end_idx = self.timestamp_to_index[to_timestamp]
        
        path_indices = self._dijkstra_shortest_path(start_idx, end_idx)
        return [self.nodes[i] for i in path_indices]
    
    def get_nodes(self) -> List[MSGraphNode]:
        """Get all graph nodes."""
        return self.nodes.copy()
    
    def contains_timestamp_on_main_path(self, timestamp: str) -> bool:
        """
        Check if timestamp is on the main structural path.
        
        Args:
            timestamp: Timestamp to check
            
        Returns:
            True if timestamp is on main path
        """
        return timestamp in self.main_path_timestamps
    
    def is_near_node(self, timestamp: str, radius: int = None) -> bool:
        """
        Check if timestamp is near any graph node.
        
        Args:
            timestamp: Timestamp to check
            radius: Search radius (uses default if None)
            
        Returns:
            True if timestamp is near a node
        """
        if radius is None:
            radius = self.ZONE_INFLUENCE_RADIUS
        
        target_time = self._parse_timestamp(timestamp)
        
        for node in self.nodes:
            node_time = self._parse_timestamp(node.timestamp)
            time_diff = abs(target_time - node_time)
            
            # Convert to hours for comparison
            time_diff_hours = time_diff / 3600
            
            if time_diff_hours <= radius:
                return True
        
        return False
    
    def get_nearby_nodes(self, timestamp: str, radius: int = None) -> List[MSGraphNode]:
        """
        Get nodes near a given timestamp.
        
        Args:
            timestamp: Target timestamp
            radius: Search radius in hours
            
        Returns:
            List of nearby nodes
        """
        if radius is None:
            radius = self.ZONE_INFLUENCE_RADIUS
        
        target_time = self._parse_timestamp(timestamp)
        nearby_nodes = []
        
        for node in self.nodes:
            node_time = self._parse_timestamp(node.timestamp)
            time_diff = abs(target_time - node_time)
            time_diff_hours = time_diff / 3600
            
            if time_diff_hours <= radius:
                nearby_nodes.append(node)
        
        return nearby_nodes
    
    def get_structure_density(self, timestamp: str, radius: int = None) -> float:
        """
        Get structure density around a timestamp.
        
        Args:
            timestamp: Target timestamp
            radius: Search radius in hours
            
        Returns:
            Structure density (number of nodes per hour)
        """
        if radius is None:
            radius = self.ZONE_INFLUENCE_RADIUS
        
        nearby_nodes = self.get_nearby_nodes(timestamp, radius)
        return len(nearby_nodes) / max(radius, 1)
    
    def get_graph_statistics(self) -> Dict:
        """Get comprehensive graph statistics."""
        if not self.nodes:
            return {}
        
        # Count structure types
        structure_counts = defaultdict(int)
        for node in self.nodes:
            structure_counts[node.structure_type.value] += 1
        
        # Calculate edge statistics
        total_edges = sum(len(edges) for edges in self.adj_list) // 2  # Undirected graph
        avg_degree = (2 * total_edges) / len(self.nodes) if self.nodes else 0
        
        return {
            'total_nodes': len(self.nodes),
            'total_edges': total_edges,
            'average_degree': avg_degree,
            'structure_counts': dict(structure_counts),
            'main_path_length': len(self.main_path_timestamps),
            'time_span_hours': self._get_time_span_hours(),
        }
    
    def _get_time_span_hours(self) -> float:
        """Get time span of the graph in hours."""
        if len(self.nodes) < 2:
            return 0.0
        
        timestamps = [self._parse_timestamp(node.timestamp) for node in self.nodes]
        return (max(timestamps) - min(timestamps)) / 3600
    
    def clear(self) -> None:
        """Clear all graph data."""
        self.nodes.clear()
        self.adj_list.clear()
        self.timestamp_to_index.clear()
        self.main_path_timestamps.clear()
        self._timestamp_cache.clear()
    
    def to_dict(self) -> Dict:
        """Convert graph to dictionary representation."""
        return {
            'nodes': [
                {
                    'timestamp': node.timestamp,
                    'price': node.price,
                    'structure_type': node.structure_type.value,
                    'index': node.index
                }
                for node in self.nodes
            ],
            'edges': [
                {
                    'from': i,
                    'to': edge.to_node,
                    'weight': edge.weight
                }
                for i, edges in enumerate(self.adj_list)
                for edge in edges
                if i < edge.to_node  # Avoid duplicates in undirected graph
            ],
            'main_path_timestamps': list(self.main_path_timestamps),
            'statistics': self.get_graph_statistics()
        }
    
    def __len__(self) -> int:
        """Get number of nodes in the graph."""
        return len(self.nodes)
    
    def __str__(self) -> str:
        """String representation of the graph."""
        return f"MarketStructureGraph(nodes={len(self.nodes)}, edges={sum(len(edges) for edges in self.adj_list) // 2})"
