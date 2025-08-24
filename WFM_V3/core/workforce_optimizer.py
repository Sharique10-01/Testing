# core/workforce_optimizer.py
import math
import logging
from datetime import datetime, timedelta
from typing import List, Tuple, Optional, Dict
from copy import deepcopy

# Import models (from previous artifact)
from models import (
    ProjectConfig, DailyWorkforce, DailyProgress, WeeklyHiring,
    OptimizationResult, ProjectStatus, ProductivityRates,
    WorkerType, MeterType, SimulationInput, SimulationResult
)

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class WorkforceOptimizer:
    """Core optimization engine for workforce planning"""
    
    def __init__(self, config: ProjectConfig):
        self.config = config
        self.productivity = config.productivity
        
    def optimize(self) -> OptimizationResult:
        """Main optimization method"""
        logger.info("Starting workforce optimization...")
        
        # Step 1: Calculate theoretical minimum workforce needed
        min_tech, min_help = self._calculate_theoretical_minimum()
        logger.debug(f"Theoretical minimum: {min_tech} technicians, {min_help} helpers")
        
        # Step 2: Check if current workforce can meet deadline
        can_complete, completion_day = self._check_current_workforce_feasibility()
        
        if can_complete and completion_day <= self.config.total_days:
            logger.info("Current workforce can meet deadline")
            return self._optimize_with_current_workforce()
        
        # Step 3: Calculate additional hiring needed
        logger.info("Additional hiring required")
        return self._optimize_with_hiring()
    
    def _calculate_theoretical_minimum(self) -> Tuple[int, int]:
        """Calculate theoretical minimum workforce ignoring constraints"""
        total_days = self.config.total_days
        base_days = min(self.productivity.peaking_period_days, total_days)
        peak_days = max(0, total_days - base_days)
        
        # Calculate total work capacity needed
        dtr_work = self.config.total_dtr_meters
        sp_work = self.config.total_sp_meters
        
        # Calculate daily rates
        base_dtr_rate = self.productivity.base_dtr_per_team * self.productivity.dtr_efficiency
        peak_dtr_rate = self.productivity.peak_dtr_per_team * self.productivity.dtr_efficiency
        base_sp_rate = self.productivity.base_sp_per_tech * self.productivity.sp_efficiency
        peak_sp_rate = self.productivity.peak_sp_per_tech * self.productivity.sp_efficiency
        
        # Calculate minimum teams needed for DTR
        total_dtr_capacity_needed = dtr_work
        available_dtr_capacity = base_days * base_dtr_rate + peak_days * peak_dtr_rate
        min_dtr_teams = math.ceil(total_dtr_capacity_needed / available_dtr_capacity)
        
        # Calculate technicians for SP work
        # Account for technicians freed after DTR completion
        dtr_completion_days = math.ceil(dtr_work / (min_dtr_teams * 
                                      ((base_dtr_rate * base_days + peak_dtr_rate * peak_days) / total_days)))
        
        # Minimum technicians = DTR teams * 2
        min_technicians = max(min_dtr_teams * 2, 
                            math.ceil(sp_work / (base_days * base_sp_rate + peak_days * peak_sp_rate)))
        min_helpers = min_dtr_teams
        
        return min_technicians, min_helpers
    
    def _check_current_workforce_feasibility(self) -> Tuple[bool, int]:
        """Check if current workforce can complete project"""
        simulation = self._simulate_project(
            self.config.initial_technicians,
            self.config.initial_helpers,
            []  # No additional hiring
        )
        
        if simulation and simulation.project_completion_day:
            return True, simulation.project_completion_day
        return False, float('inf')
    
    def _optimize_with_current_workforce(self) -> OptimizationResult:
        """Optimize using only current workforce"""
        result = self._simulate_project(
            self.config.initial_technicians,
            self.config.initial_helpers,
            []
        )
        
        # Check for excess workforce
        min_tech, min_help = self._calculate_minimum_needed_workforce()
        if self.config.initial_technicians > min_tech:
            excess_tech = self.config.initial_technicians - min_tech
            result.add_note(f"Excess technicians available: {excess_tech}")
            result.initial_technicians_used = min_tech
        else:
            result.initial_technicians_used = self.config.initial_technicians
            
        if self.config.initial_helpers > min_help:
            excess_help = self.config.initial_helpers - min_help
            result.add_note(f"Excess helpers available: {excess_help}")
            result.initial_helpers_used = min_help
        else:
            result.initial_helpers_used = self.config.initial_helpers
            
        result.status = ProjectStatus.FEASIBLE
        return result
    
    def _optimize_with_hiring(self) -> OptimizationResult:
        """Optimize with additional hiring"""
        # Start with current workforce
        total_technicians = self.config.initial_technicians
        total_helpers = self.config.initial_helpers
        weekly_hiring = []
        
        # Simulate week by week
        for week in range(1, self.config.total_weeks + 1):
            week_start = (week - 1) * 7 + 1
            week_end = min(week * 7, self.config.total_days)
            
            # Calculate remaining work at start of week
            temp_result = self._simulate_project(
                total_technicians, 
                total_helpers,
                weekly_hiring
            )
            
            if temp_result.project_completion_day and temp_result.project_completion_day <= self.config.total_days:
                # Can complete with current workforce
                continue
                
            # Calculate additional hiring needed
            remaining_days = self.config.total_days - week_end
            if remaining_days <= 0:
                continue
                
            # Get remaining work from simulation
            last_day = temp_result.daily_schedule[-1] if temp_result.daily_schedule else None
            if not last_day:
                continue
                
            remaining_dtr = last_day.remaining_dtr
            remaining_sp = last_day.remaining_sp
            
            # Calculate workforce needed for remaining work
            needed_tech, needed_help = self._calculate_workforce_for_work(
                remaining_dtr, remaining_sp, remaining_days
            )
            
            # Calculate hiring needed
            tech_gap = max(0, needed_tech - total_technicians)
            help_gap = max(0, needed_help - total_helpers)
            
            # Apply hiring constraints
            tech_to_hire = min(tech_gap, self.config.weekly_tech_hiring_capacity)
            help_to_hire = min(help_gap, self.config.weekly_helper_hiring_capacity)
            
            if tech_to_hire > 0 or help_to_hire > 0:
                hiring = WeeklyHiring(
                    week_number=week,
                    start_day=week_start,
                    end_day=week_end,
                    technicians_to_hire=tech_to_hire,
                    helpers_to_hire=help_to_hire,
                    total_technicians=total_technicians + tech_to_hire,
                    total_helpers=total_helpers + help_to_hire,
                    work_remaining_dtr=remaining_dtr,
                    work_remaining_sp=remaining_sp,
                    days_remaining=remaining_days,
                    hiring_reason=f"Gap: {tech_gap}T, {help_gap}H needed"
                )
                weekly_hiring.append(hiring)
                
                # Update totals for next week
                total_technicians += tech_to_hire
                total_helpers += help_to_hire
        
        # Final simulation with all hiring
        result = self._simulate_project(
            self.config.initial_technicians,
            self.config.initial_helpers,
            weekly_hiring
        )
        
        # Check if deadline can be met
        if result.project_completion_day and result.project_completion_day <= self.config.total_days:
            result.status = ProjectStatus.NEEDS_HIRING
            result.add_note(f"Project can be completed with additional hiring")
        else:
            result.status = ProjectStatus.INFEASIBLE
            result.add_warning(f"Cannot meet deadline even with maximum hiring")
            
            # Calculate theoretical minimum needed
            min_tech, min_help = self._calculate_theoretical_minimum()
            result.add_warning(f"Theoretical minimum needed: {min_tech} technicians, {min_help} helpers")
            
        return result
    
    def _calculate_minimum_needed_workforce(self) -> Tuple[int, int]:
        """Calculate minimum workforce that can still meet deadline"""
        # Binary search for minimum workforce
        low_tech = 1
        high_tech = self.config.initial_technicians
        min_tech = high_tech
        
        while low_tech <= high_tech:
            mid_tech = (low_tech + high_tech) // 2
            # Proportional helpers
            mid_help = math.ceil(mid_tech / 2)
            
            result = self._simulate_project(mid_tech, mid_help, [])
            
            if result.project_completion_day and result.project_completion_day <= self.config.total_days:
                min_tech = mid_tech
                high_tech = mid_tech - 1
            else:
                low_tech = mid_tech + 1
        
        min_help = math.ceil(min_tech / 2)
        return min_tech, min_help
    
    def _calculate_workforce_for_work(self, dtr_remaining: int, sp_remaining: int, days_available: int) -> Tuple[int, int]:
        """Calculate workforce needed for specific amount of work"""
        if days_available <= 0:
            return 0, 0
            
        # Determine productivity period
        base_days = min(self.productivity.peaking_period_days, days_available)
        peak_days = max(0, days_available - base_days)
        
        # Average daily rates
        if days_available <= self.productivity.peaking_period_days:
            dtr_rate = self.productivity.base_dtr_per_team * self.productivity.dtr_efficiency
            sp_rate = self.productivity.base_sp_per_tech * self.productivity.sp_efficiency
        else:
            # Weighted average
            total_days = base_days + peak_days
            dtr_rate = (base_days * self.productivity.base_dtr_per_team * self.productivity.dtr_efficiency +
                       peak_days * self.productivity.peak_dtr_per_team * self.productivity.dtr_efficiency) / total_days
            sp_rate = (base_days * self.productivity.base_sp_per_tech * self.productivity.sp_efficiency +
                      peak_days * self.productivity.peak_sp_per_tech * self.productivity.sp_efficiency) / total_days
        
        # Calculate teams needed
        dtr_teams_needed = math.ceil(dtr_remaining / (dtr_rate * days_available)) if dtr_remaining > 0 else 0
        sp_techs_needed = math.ceil(sp_remaining / (sp_rate * days_available)) if sp_remaining > 0 else 0
        
        # Total workforce
        total_technicians = max(dtr_teams_needed * 2, sp_techs_needed)
        total_helpers = dtr_teams_needed
        
        return total_technicians, total_helpers
    
    def _simulate_project(self, initial_technicians: int, initial_helpers: int, 
                         weekly_hiring: List[WeeklyHiring]) -> OptimizationResult:
        """Simulate complete project execution"""
        result = OptimizationResult(
            config=self.config,
            status=ProjectStatus.FEASIBLE,
            min_technicians_needed=0,
            min_helpers_needed=0,
            initial_technicians_used=initial_technicians,
            initial_helpers_used=initial_helpers,
            total_technicians_hired=sum(h.technicians_to_hire for h in weekly_hiring),
            total_helpers_hired=sum(h.helpers_to_hire for h in weekly_hiring),
            peak_technicians=initial_technicians,
            peak_helpers=initial_helpers,
            weekly_hiring_plan=weekly_hiring,
            daily_schedule=[]
        )
        
        # Track workforce
        current_technicians = initial_technicians
        current_helpers = initial_helpers
        hired_helpers = 0  # Track helpers hired during project
        
        # Track progress
        dtr_completed = 0
        sp_completed = 0
        dtr_work_complete = False
        sp_80_reached = False
        workforce_reduced = False
        
        # Simulate each day
        for day in range(1, self.config.total_days + 1):
            date = self.config.start_date + timedelta(days=day-1)
            
            # Check for weekly hiring (happens at start of week)
            week_num = self.config.get_week_number(day)
            if self.config.get_day_of_week(day) == 1 and week_num > 1:
                # Apply hiring from previous week
                for hire in weekly_hiring:
                    if hire.week_number == week_num - 1:
                        current_technicians += hire.technicians_to_hire
                        current_helpers += hire.helpers_to_hire
                        hired_helpers += hire.helpers_to_hire
                        logger.debug(f"Day {day}: Hired {hire.technicians_to_hire}T, {hire.helpers_to_hire}H")
            
            # Update peak workforce
            result.peak_technicians = max(result.peak_technicians, current_technicians)
            result.peak_helpers = max(result.peak_helpers, current_helpers)
            
            # Check for DTR completion and helper removal
            if dtr_completed >= self.config.total_dtr_meters and not dtr_work_complete:
                dtr_work_complete = True
                result.dtr_completion_day = day - 1
                result.dtr_completion_date = date - timedelta(days=1)
                
                # Remove hired helpers when DTR completes
                if hired_helpers > 0:
                    helpers_to_remove = hired_helpers
                    current_helpers = max(0, current_helpers - helpers_to_remove)
                    result.helpers_released_after_dtr = helpers_to_remove
                    logger.debug(f"Day {day}: DTR complete, removed {helpers_to_remove} hired helpers")
            
            # Calculate remaining work
            remaining_dtr = max(0, self.config.total_dtr_meters - dtr_completed)
            remaining_sp = max(0, self.config.total_sp_meters - sp_completed)
            
            # Determine productivity rates
            if day <= self.productivity.peaking_period_days:
                dtr_rate = self.productivity.base_dtr_per_team * self.productivity.dtr_efficiency
                sp_rate = self.productivity.base_sp_per_tech * self.productivity.sp_efficiency
            else:
                dtr_rate = self.productivity.peak_dtr_per_team * self.productivity.dtr_efficiency
                sp_rate = self.productivity.peak_sp_per_tech * self.productivity.sp_efficiency
            
            # Form teams and allocate work
            workforce = DailyWorkforce(day, date, current_technicians, current_helpers)
            workforce.calculate_teams(remaining_dtr, remaining_sp)
            
            # Calculate daily installations
            dtr_today = min(remaining_dtr, int(workforce.dtr_teams_formed * dtr_rate))
            
            # SP work by excess technicians and DTR teams if quota met
            sp_techs_available = workforce.sp_technicians
            if dtr_today < workforce.dtr_teams_formed * dtr_rate and remaining_dtr == 0:
                # DTR teams can work on SP after DTR done
                sp_techs_available = current_technicians
            
            sp_today = min(remaining_sp, int(sp_techs_available * sp_rate))
            
            # Update progress
            dtr_completed += dtr_today
            sp_completed += sp_today
            
            # Check for 80% SP milestone and workforce reduction
            if not sp_80_reached and sp_completed >= self.config.sp_80_milestone:
                sp_80_reached = True
                result.sp_80_milestone_day = day
                result.sp_80_milestone_date = date
                
                if not workforce_reduced:
                    # Reduce to 10% of peak technicians
                    retained = max(1, math.ceil(0.1 * result.peak_technicians))
                    current_technicians = retained
                    current_helpers = 0  # All helpers released
                    workforce_reduced = True
                    result.technicians_retained_after_80 = retained
                    result.workforce_reduction_day = day
                    logger.debug(f"Day {day}: 80% milestone reached, reduced to {retained} technicians")
            
            # Record daily progress
            daily = DailyProgress(
                day_number=day,
                date=date,
                technicians=current_technicians,
                helpers=current_helpers,
                dtr_teams=workforce.dtr_teams_formed,
                sp_technicians=sp_techs_available,
                dtr_installed_today=dtr_today,
                sp_installed_today=sp_today,
                cumulative_dtr=dtr_completed,
                cumulative_sp=sp_completed,
                remaining_dtr=remaining_dtr - dtr_today,
                remaining_sp=remaining_sp - sp_today,
                dtr_completed=dtr_completed >= self.config.total_dtr_meters,
                sp_80_reached=sp_80_reached,
                sp_completed=sp_completed >= self.config.total_sp_meters,
                workforce_reduced=workforce_reduced
            )
            result.daily_schedule.append(daily)
            
            # Check for project completion
            if dtr_completed >= self.config.total_dtr_meters and sp_completed >= self.config.total_sp_meters:
                result.project_completion_day = day
                result.project_completion_date = date
                result.status = ProjectStatus.COMPLETED
                logger.info(f"Project completed on day {day}")
                break
        
        # Calculate final metrics
        result.calculate_metrics()
        
        # Set theoretical minimums
        min_tech, min_help = self._calculate_theoretical_minimum()
        result.min_technicians_needed = min_tech
        result.min_helpers_needed = min_help
        
        return result
    
    def simulate_progress(self, simulation_input: SimulationInput, 
                         optimization_result: OptimizationResult) -> SimulationResult:
        """Compare actual progress with optimal plan"""
        # Calculate days elapsed
        days_elapsed = (simulation_input.current_date - self.config.start_date).days + 1
        days_remaining = self.config.total_days - days_elapsed
        
        # Get planned progress by current day
        planned_dtr = 0
        planned_sp = 0
        
        for day_progress in optimization_result.daily_schedule:
            if day_progress.day_number <= days_elapsed:
                planned_dtr = day_progress.cumulative_dtr
                planned_sp = day_progress.cumulative_sp
            else:
                break
        
        # Calculate variances
        dtr_variance = simulation_input.actual_dtr_completed - planned_dtr
        sp_variance = simulation_input.actual_sp_completed - planned_sp
        
        # Calculate current rates
        current_dtr_rate = simulation_input.actual_dtr_completed / days_elapsed if days_elapsed > 0 else 0
        current_sp_rate = simulation_input.actual_sp_completed / days_elapsed if days_elapsed > 0 else 0
        
        # Project completion
        remaining_dtr = self.config.total_dtr_meters - simulation_input.actual_dtr_completed
        remaining_sp = self.config.total_sp_meters - simulation_input.actual_sp_completed
        
        projected_dtr_days = math.ceil(remaining_dtr / current_dtr_rate) if current_dtr_rate > 0 else float('inf')
        projected_sp_days = math.ceil(remaining_sp / current_sp_rate) if current_sp_rate > 0 else float('inf')
        
        projected_completion_days = max(projected_dtr_days, projected_sp_days)
        projected_completion_day = days_elapsed + projected_completion_days
        projected_completion_date = simulation_input.current_date + timedelta(days=projected_completion_days)
        
        # Status calculation
        is_on_track = projected_completion_day <= self.config.total_days
        days_ahead_behind = self.config.total_days - projected_completion_day
        
        # Create result
        result = SimulationResult(
            simulation_input=simulation_input,
            original_plan=optimization_result,
            days_elapsed=days_elapsed,
            days_remaining=days_remaining,
            planned_dtr_by_now=planned_dtr,
            planned_sp_by_now=planned_sp,
            dtr_variance=dtr_variance,
            sp_variance=sp_variance,
            current_dtr_rate=current_dtr_rate,
            current_sp_rate=current_sp_rate,
            projected_dtr_completion_day=days_elapsed + projected_dtr_days if projected_dtr_days != float('inf') else None,
            projected_sp_completion_day=days_elapsed + projected_sp_days if projected_sp_days != float('inf') else None,
            projected_completion_date=projected_completion_date if projected_completion_days != float('inf') else None,
            is_on_track=is_on_track,
            days_ahead_behind=days_ahead_behind
        )
        
        # Add recommendations
        if not is_on_track:
            if days_ahead_behind < -7:
                result.add_recommendation("Project is significantly behind schedule. Consider emergency hiring.")
            elif days_ahead_behind < 0:
                result.add_recommendation("Project is behind schedule. Review workforce allocation.")
            
            # Calculate additional workforce needed
            work_rate_needed = (remaining_dtr + remaining_sp) / days_remaining if days_remaining > 0 else 0
            current_rate = current_dtr_rate + current_sp_rate
            if current_rate < work_rate_needed:
                rate_gap = work_rate_needed - current_rate
                result.add_recommendation(f"Need to increase daily installation rate by {rate_gap:.1f} meters/day")
        else:
            if days_ahead_behind > 7:
                result.add_recommendation("Project is ahead of schedule. Consider reallocating resources.")
            result.add_recommendation("Project is on track to meet deadline.")
        
        return result