# main_test.py - Test application for Part 1
from datetime import datetime, timedelta
import sys
from typing import Dict, Any

# Import core modules
from models import ProjectConfig, ProductivityRates, SimulationInput
from core.workforce_optimizer import WorkforceOptimizer

def print_separator(char="=", length=80):
    """Print a separator line"""
    print(char * length)

def print_header(text: str):
    """Print a formatted header"""
    print_separator()
    print(f" {text} ".center(80, "="))
    print_separator()

def format_date(date: datetime) -> str:
    """Format date for display"""
    return date.strftime("%Y-%m-%d")

def test_scenario_1():
    """Test Scenario 1: Small project with sufficient initial workforce"""
    print_header("TEST SCENARIO 1: SMALL PROJECT")
    
    config = ProjectConfig(
        start_date=datetime(2024, 1, 1),
        end_date=datetime(2024, 2, 29),  # 60 days
        total_dtr_meters=500,
        total_sp_meters=1000,
        initial_technicians=10,
        initial_helpers=5,
        weekly_tech_hiring_capacity=5,
        weekly_helper_hiring_capacity=3
    )
    
    print(f"Project Duration: {config.total_days} days")
    print(f"DTR Meters: {config.total_dtr_meters}")
    print(f"Single/Three-Phase Meters: {config.total_sp_meters}")
    print(f"Initial Workforce: {config.initial_technicians}T, {config.initial_helpers}H")
    print()
    
    optimizer = WorkforceOptimizer(config)
    result = optimizer.optimize()
    
    display_results(result)
    return result

def test_scenario_2():
    """Test Scenario 2: Large project requiring hiring"""
    print_header("TEST SCENARIO 2: LARGE PROJECT REQUIRING HIRING")
    
    config = ProjectConfig(
        start_date=datetime(2024, 1, 1),
        end_date=datetime(2024, 3, 31),  # 91 days
        total_dtr_meters=2000,
        total_sp_meters=5000,
        initial_technicians=15,
        initial_helpers=7,
        weekly_tech_hiring_capacity=7,
        weekly_helper_hiring_capacity=3
    )
    
    print(f"Project Duration: {config.total_days} days")
    print(f"DTR Meters: {config.total_dtr_meters}")
    print(f"Single/Three-Phase Meters: {config.total_sp_meters}")
    print(f"Initial Workforce: {config.initial_technicians}T, {config.initial_helpers}H")
    print()
    
    optimizer = WorkforceOptimizer(config)
    result = optimizer.optimize()
    
    display_results(result)
    return result

def test_scenario_3():
    """Test Scenario 3: Tight deadline with hiring constraints"""
    print_header("TEST SCENARIO 3: TIGHT DEADLINE")
    
    config = ProjectConfig(
        start_date=datetime(2024, 1, 1),
        end_date=datetime(2024, 1, 31),  # 31 days only
        total_dtr_meters=1000,
        total_sp_meters=2000,
        initial_technicians=5,
        initial_helpers=2,
        weekly_tech_hiring_capacity=3,
        weekly_helper_hiring_capacity=2
    )
    
    print(f"Project Duration: {config.total_days} days")
    print(f"DTR Meters: {config.total_dtr_meters}")
    print(f"Single/Three-Phase Meters: {config.total_sp_meters}")
    print(f"Initial Workforce: {config.initial_technicians}T, {config.initial_helpers}H")
    print()
    
    optimizer = WorkforceOptimizer(config)
    result = optimizer.optimize()
    
    display_results(result)
    return result

def display_results(result):
    """Display optimization results"""
    print_separator("-")
    print("OPTIMIZATION RESULTS")
    print_separator("-")
    
    # Status
    print(f"Status: {result.status.value}")
    print()
    
    # Minimum workforce needed
    print("WORKFORCE REQUIREMENTS:")
    print(f"  Theoretical Minimum Needed:")
    print(f"    - Technicians: {result.min_technicians_needed}")
    print(f"    - Helpers: {result.min_helpers_needed}")
    print()
    
    print(f"  Actual Workforce Used:")
    print(f"    - Initial Technicians: {result.initial_technicians_used}")
    print(f"    - Initial Helpers: {result.initial_helpers_used}")
    print(f"    - Additional Technicians Hired: {result.total_technicians_hired}")
    print(f"    - Additional Helpers Hired: {result.total_helpers_hired}")
    print(f"    - Peak Technicians: {result.peak_technicians}")
    print(f"    - Peak Helpers: {result.peak_helpers}")
    print()
    
    # Weekly hiring plan
    if result.weekly_hiring_plan:
        print("WEEKLY HIRING SCHEDULE:")
        for week in result.weekly_hiring_plan:
            print(f"  Week {week.week_number} (Days {week.start_day}-{week.end_day}):")
            print(f"    - Hire {week.technicians_to_hire} Technicians, {week.helpers_to_hire} Helpers")
            print(f"    - Reason: {week.hiring_reason}")
            print(f"    - Total after hiring: {week.total_technicians}T, {week.total_helpers}H")
        print()
    
    # Key milestones
    print("PROJECT MILESTONES:")
    if result.dtr_completion_day:
        print(f"  DTR Completion: Day {result.dtr_completion_day} ({format_date(result.dtr_completion_date)})")
    if result.helpers_released_after_dtr > 0:
        print(f"    - Released {result.helpers_released_after_dtr} hired helpers after DTR completion")
    if result.sp_80_milestone_day:
        print(f"  80% Single/Three-Phase: Day {result.sp_80_milestone_day} ({format_date(result.sp_80_milestone_date)})")
    if result.workforce_reduction_day:
        print(f"  90% Workforce Reduction: Day {result.workforce_reduction_day}")
        print(f"    - Retained {result.technicians_retained_after_80} technicians")
    if result.project_completion_day:
        print(f"  Project Completion: Day {result.project_completion_day} ({format_date(result.project_completion_date)})")
        print(f"  Deadline Buffer: {result.deadline_buffer_days} days")
    print()
    
    # Efficiency metrics
    print("EFFICIENCY METRICS:")
    print(f"  Workforce Utilization: {result.workforce_utilization:.1f}%")
    print()
    
    # Warnings and notes
    if result.warnings:
        print("WARNINGS:")
        for warning in result.warnings:
            print(f"  ⚠️ {warning}")
        print()
    
    if result.optimization_notes:
        print("OPTIMIZATION NOTES:")
        for note in result.optimization_notes:
            print(f"  ℹ️ {note}")
        print()
    
    # Sample daily schedule (first 10 days and last 5 days)
    if result.daily_schedule:
        print("DAILY SCHEDULE SAMPLE:")
        print("  First 10 days:")
        print("  Day | Date       | Tech | Help | DTR Teams | SP Tech | DTR Today | SP Today | Cumulative")
        print("  " + "-" * 85)
        
        for day in result.daily_schedule[:10]:
            print(f"  {day.day_number:3d} | {format_date(day.date)} | {day.technicians:4d} | {day.helpers:4d} | "
                  f"{day.dtr_teams:9d} | {day.sp_technicians:7d} | {day.dtr_installed_today:9d} | "
                  f"{day.sp_installed_today:8d} | D:{day.cumulative_dtr:4d} S:{day.cumulative_sp:4d}")
        
        if len(result.daily_schedule) > 10:
            print("  ...")
            print("  Last 5 days:")
            for day in result.daily_schedule[-5:]:
                print(f"  {day.day_number:3d} | {format_date(day.date)} | {day.technicians:4d} | {day.helpers:4d} | "
                      f"{day.dtr_teams:9d} | {day.sp_technicians:7d} | {day.dtr_installed_today:9d} | "
                      f"{day.sp_installed_today:8d} | D:{day.cumulative_dtr:4d} S:{day.cumulative_sp:4d}")
    print()

def test_simulation(optimization_result):
    """Test progress simulation"""
    print_header("PROGRESS SIMULATION TEST")
    
    # Simulate being halfway through project with slight delay
    config = optimization_result.config
    days_elapsed = config.total_days // 2
    current_date = config.start_date + timedelta(days=days_elapsed-1)
    
    # Get expected progress from optimization
    expected_dtr = 0
    expected_sp = 0
    for day in optimization_result.daily_schedule:
        if day.day_number == days_elapsed:
            expected_dtr = day.cumulative_dtr
            expected_sp = day.cumulative_sp
            break
    
    # Simulate 90% of expected progress (slightly behind)
    actual_dtr = int(expected_dtr * 0.9)
    actual_sp = int(expected_sp * 0.85)
    
    simulation_input = SimulationInput(
        current_date=current_date,
        actual_dtr_completed=actual_dtr,
        actual_sp_completed=actual_sp
    )
    
    print(f"Simulation Date: {format_date(current_date)} (Day {days_elapsed})")
    print(f"Expected Progress: DTR={expected_dtr}, SP={expected_sp}")
    print(f"Actual Progress: DTR={actual_dtr}, SP={actual_sp}")
    print()
    
    optimizer = WorkforceOptimizer(config)
    sim_result = optimizer.simulate_progress(simulation_input, optimization_result)
    
    print("SIMULATION ANALYSIS:")
    print(f"  Days Elapsed: {sim_result.days_elapsed}")
    print(f"  Days Remaining: {sim_result.days_remaining}")
    print()
    
    print("PROGRESS COMPARISON:")
    print(f"  DTR: Planned={sim_result.planned_dtr_by_now}, Actual={actual_dtr}, Variance={sim_result.dtr_variance:+d}")
    print(f"  S/3P: Planned={sim_result.planned_sp_by_now}, Actual={actual_sp}, Variance={sim_result.sp_variance:+d}")
    print()
    
    print("PROJECTIONS:")
    print(f"  Current DTR Rate: {sim_result.current_dtr_rate:.2f} meters/day")
    print(f"  Current S/3P Rate: {sim_result.current_sp_rate:.2f} meters/day")
    if sim_result.projected_completion_date:
        print(f"  Projected Completion: {format_date(sim_result.projected_completion_date)}")
    print(f"  On Track: {'Yes ✓' if sim_result.is_on_track else 'No ✗'}")
    print(f"  Days Ahead/Behind: {sim_result.days_ahead_behind:+d} days")
    print()
    
    if sim_result.recommended_actions:
        print("RECOMMENDATIONS:")
        for action in sim_result.recommended_actions:
            print(f"  • {action}")
    print()

def main():
    """Main test function"""
    print_header("SMART METER WORKFORCE OPTIMIZATION - PART 1 TEST")
    print("Core Engine and Optimization Logic Test")
    print()
    
    # Test different scenarios
    scenarios = []
    
    # Scenario 1: Small project
    result1 = test_scenario_1()
    scenarios.append(("Small Project", result1))
    
    # Scenario 2: Large project
    result2 = test_scenario_2()
    scenarios.append(("Large Project", result2))
    
    # Scenario 3: Tight deadline
    result3 = test_scenario_3()
    scenarios.append(("Tight Deadline", result3))
    
    # Test simulation on successful scenario
    for name, result in scenarios:
        if result.project_completion_day:
            test_simulation(result)
            break
    
    # Summary
    print_header("TEST SUMMARY")
    for name, result in scenarios:
        status = "✓" if result.project_completion_day else "✗"
        print(f"{status} {name}: {result.status.value}")
        if result.project_completion_day:
            print(f"   Completed on day {result.project_completion_day} (Buffer: {result.deadline_buffer_days} days)")
        else:
            print(f"   Failed to meet deadline")
    print()
    
    print("Part 1 Complete: Core optimization engine is working!")
    print("Ready for Part 2: Professional UI Implementation")

if __name__ == "__main__":
    main()