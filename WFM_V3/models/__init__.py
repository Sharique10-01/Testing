# models/__init__.py
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Optional
from enum import Enum
import math

class WorkerType(Enum):
    TECHNICIAN = "Technician"
    HELPER = "Helper"

class MeterType(Enum):
    DTR = "DTR/Feeder"
    SINGLE_THREE_PHASE = "Single/Three-Phase"

class ProjectStatus(Enum):
    FEASIBLE = "Feasible - Can meet deadline"
    NEEDS_HIRING = "Needs additional hiring"
    INFEASIBLE = "Cannot meet deadline with constraints"
    COMPLETED = "Project completed"

@dataclass
class ProductivityRates:
    """Productivity rates for different periods and meter types"""
    base_dtr_per_team: int = 5  # Per team per day at 80% efficiency
    peak_dtr_per_team: int = 9  # Per team per day at 80% efficiency
    base_sp_per_tech: int = 5   # Per technician per day at 100% efficiency
    peak_sp_per_tech: int = 9   # Per technician per day at 100% efficiency
    dtr_efficiency: float = 0.8  # 80% efficiency for DTR teams
    sp_efficiency: float = 1.0   # 100% efficiency for SP work
    peaking_period_days: int = 15  # Days until peak productivity

@dataclass
class ProjectConfig:
    """Main project configuration and input parameters"""
    # Timeline
    start_date: datetime
    end_date: datetime
    
    # Quantities
    total_dtr_meters: int
    total_sp_meters: int
    
    # Initial workforce
    initial_technicians: int
    initial_helpers: int
    
    # Hiring constraints
    weekly_tech_hiring_capacity: int
    weekly_helper_hiring_capacity: int
    
    # Productivity parameters
    productivity: ProductivityRates = field(default_factory=ProductivityRates)
    
    @property
    def total_days(self) -> int:
        """Calculate total project days"""
        return (self.end_date - self.start_date).days + 1
    
    @property
    def total_weeks(self) -> int:
        """Calculate total project weeks"""
        return math.ceil(self.total_days / 7)
    
    @property
    def sp_80_milestone(self) -> int:
        """Calculate 80% milestone for Single/Three-Phase meters"""
        return math.ceil(0.8 * self.total_sp_meters)
    
    @property
    def sp_20_remaining(self) -> int:
        """Calculate remaining 20% after milestone"""
        return self.total_sp_meters - self.sp_80_milestone
    
    def get_day_of_week(self, day_num: int) -> int:
        """Get which day of the week (1-7) for a given project day"""
        return ((day_num - 1) % 7) + 1
    
    def get_week_number(self, day_num: int) -> int:
        """Get which week number for a given project day"""
        return math.ceil(day_num / 7)
    
    def validate(self) -> Tuple[bool, List[str]]:
        """Validate configuration parameters"""
        errors = []
        
        if self.end_date <= self.start_date:
            errors.append("End date must be after start date")
        
        if self.total_dtr_meters < 0:
            errors.append("DTR meters must be non-negative")
            
        if self.total_sp_meters < 0:
            errors.append("Single/Three-Phase meters must be non-negative")
            
        if self.initial_technicians < 0:
            errors.append("Initial technicians must be non-negative")
            
        if self.initial_helpers < 0:
            errors.append("Initial helpers must be non-negative")
            
        if self.weekly_tech_hiring_capacity < 0:
            errors.append("Weekly technician hiring capacity must be non-negative")
            
        if self.weekly_helper_hiring_capacity < 0:
            errors.append("Weekly helper hiring capacity must be non-negative")
            
        return len(errors) == 0, errors

@dataclass
class DailyWorkforce:
    """Workforce available on a specific day"""
    day_number: int
    date: datetime
    technicians: int
    helpers: int
    
    # Team formation
    dtr_teams_formed: int = 0
    sp_technicians: int = 0
    idle_technicians: int = 0
    idle_helpers: int = 0
    
    def calculate_teams(self, remaining_dtr: int, remaining_sp: int):
        """Calculate optimal team formation for the day"""
        if remaining_dtr > 0:
            # Form maximum DTR teams possible
            max_teams_by_tech = self.technicians // 2
            max_teams_by_helpers = self.helpers
            self.dtr_teams_formed = min(max_teams_by_tech, max_teams_by_helpers)
            
            # Calculate remaining workforce
            techs_in_dtr = self.dtr_teams_formed * 2
            helpers_in_dtr = self.dtr_teams_formed
            
            self.sp_technicians = self.technicians - techs_in_dtr
            self.idle_helpers = self.helpers - helpers_in_dtr
            self.idle_technicians = 0  # All available techs are utilized
        else:
            # No DTR work remaining, all technicians work on SP
            self.dtr_teams_formed = 0
            self.sp_technicians = self.technicians
            self.idle_technicians = 0
            self.idle_helpers = self.helpers  # All helpers idle when no DTR work

@dataclass
class DailyProgress:
    """Track daily installation progress"""
    day_number: int
    date: datetime
    
    # Workforce
    technicians: int
    helpers: int
    dtr_teams: int
    sp_technicians: int
    
    # Daily installations
    dtr_installed_today: int
    sp_installed_today: int
    
    # Cumulative progress
    cumulative_dtr: int
    cumulative_sp: int
    
    # Remaining work
    remaining_dtr: int
    remaining_sp: int
    
    # Milestones
    dtr_completed: bool = False
    sp_80_reached: bool = False
    sp_completed: bool = False
    workforce_reduced: bool = False

@dataclass
class WeeklyHiring:
    """Weekly hiring plan"""
    week_number: int
    start_day: int
    end_day: int
    
    # Hiring numbers
    technicians_to_hire: int
    helpers_to_hire: int
    
    # Workforce after hiring
    total_technicians: int
    total_helpers: int
    
    # Justification
    work_remaining_dtr: int
    work_remaining_sp: int
    days_remaining: int
    hiring_reason: str

@dataclass
class OptimizationResult:
    """Complete optimization results"""
    config: ProjectConfig
    status: ProjectStatus
    
    # Minimum workforce needed
    min_technicians_needed: int
    min_helpers_needed: int
    
    # Actual workforce (considering constraints)
    initial_technicians_used: int
    initial_helpers_used: int
    total_technicians_hired: int
    total_helpers_hired: int
    peak_technicians: int
    peak_helpers: int
    
    # Weekly hiring plan
    weekly_hiring_plan: List[WeeklyHiring]
    
    # Daily progress schedule
    daily_schedule: List[DailyProgress]
    
    # Key milestones
    dtr_completion_day: Optional[int] = None
    dtr_completion_date: Optional[datetime] = None
    sp_80_milestone_day: Optional[int] = None
    sp_80_milestone_date: Optional[datetime] = None
    workforce_reduction_day: Optional[int] = None
    helpers_released_after_dtr: int = 0
    technicians_retained_after_80: int = 0
    project_completion_day: Optional[int] = None
    project_completion_date: Optional[datetime] = None
    
    # Efficiency metrics
    workforce_utilization: float = 0.0
    deadline_buffer_days: int = 0
    
    # Warnings and messages
    warnings: List[str] = field(default_factory=list)
    optimization_notes: List[str] = field(default_factory=list)
    
    def add_warning(self, warning: str):
        """Add a warning message"""
        if warning not in self.warnings:
            self.warnings.append(warning)
    
    def add_note(self, note: str):
        """Add an optimization note"""
        if note not in self.optimization_notes:
            self.optimization_notes.append(note)
    
    def calculate_metrics(self):
        """Calculate efficiency metrics"""
        if self.project_completion_day:
            self.deadline_buffer_days = self.config.total_days - self.project_completion_day
            
            # Calculate utilization
            total_tech_days = sum(d.technicians for d in self.daily_schedule)
            total_helper_days = sum(d.helpers for d in self.daily_schedule)
            
            # Calculate actual work done
            total_work_days = sum(d.dtr_teams + d.sp_technicians for d in self.daily_schedule)
            
            if total_tech_days > 0:
                self.workforce_utilization = (total_work_days / total_tech_days) * 100

@dataclass
class SimulationInput:
    """Input for progress simulation"""
    current_date: datetime
    actual_dtr_completed: int
    actual_sp_completed: int
    
    @property
    def total_completed(self) -> int:
        return self.actual_dtr_completed + self.actual_sp_completed

@dataclass
class SimulationResult:
    """Results from progress simulation"""
    simulation_input: SimulationInput
    original_plan: OptimizationResult
    
    # Current status
    days_elapsed: int
    days_remaining: int
    
    # Progress comparison
    planned_dtr_by_now: int
    planned_sp_by_now: int
    dtr_variance: int  # Actual - Planned
    sp_variance: int   # Actual - Planned
    
    # Projections
    current_dtr_rate: float
    current_sp_rate: float
    projected_dtr_completion_day: Optional[int]
    projected_sp_completion_day: Optional[int]
    projected_completion_date: Optional[datetime]
    
    # Status
    is_on_track: bool
    days_ahead_behind: int  # Positive = ahead, Negative = behind
    recommended_actions: List[str] = field(default_factory=list)
    
    def add_recommendation(self, action: str):
        """Add a recommended action"""
        if action not in self.recommended_actions:
            self.recommended_actions.append(action)