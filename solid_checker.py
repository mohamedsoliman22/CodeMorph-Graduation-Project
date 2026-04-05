"""
SOLID Principle Checker for UML Diagrams
Analyzes extracted UML data against the five SOLID principles:
1. Single Responsibility Principle (SRP)
2. Open/Closed Principle (OCP)
3. Liskov Substitution Principle (LSP)
4. Interface Segregation Principle (ISP)
5. Dependency Inversion Principle (DIP)
"""

import json
from typing import Dict, List, Any
from functools import lru_cache
import hashlib

def analyze_solid_principles(uml_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze UML data against SOLID principles with caching
    
    Args:
        uml_data: Dictionary containing extracted UML data
        
    Returns:
        Dictionary with SOLID principle analysis results
    """
    if not uml_data or 'classes' not in uml_data:
        return {
            'error': 'No valid UML data provided for analysis',
            'principles': {}
        }
    
    # Create cache key based on UML data hash for performance
    data_str = json.dumps(uml_data, sort_keys=True)
    cache_key = hashlib.md5(data_str.encode()).hexdigest()
    
    return _analyze_solid_cached(cache_key, data_str)

def _analyze_solid_cached(cache_key: str, uml_data_str: str) -> Dict[str, Any]:
    """Cached version of SOLID analysis for better performance"""
    # Convert from JSON string (needed for caching)
    uml_data = json.loads(uml_data_str)
    
    classes = uml_data.get('classes', [])
    # Handle both 'relationships' and 'relations' keys for compatibility
    relationships = uml_data.get('relationships', []) or uml_data.get('relations', [])
    
    # Check for empty classes data
    if not classes:
        return {
            'overall_score': 0,
            'total_violations': 5,
            'total_adherences': 0,
            'error': 'No classes found in UML data for analysis',
            'principles': _get_empty_principles_result(False)
        }
    
    results = {
        'overall_score': 0,
        'total_violations': 0,
        'total_adherences': 0,
        'principles': {
            'SRP': analyze_srp_optimized(classes),
            'OCP': analyze_ocp_optimized(classes, relationships),
            'LSP': analyze_lsp_optimized(classes, relationships),
            'ISP': analyze_isp_optimized(classes),
            'DIP': analyze_dip_optimized(classes, relationships)
        }
    }
    
    # Calculate overall score
    adherent_count = sum(1 for p in results['principles'].values() if p['adherent'])
    results['overall_score'] = (adherent_count / 5) * 100
    results['total_adherences'] = adherent_count
    results['total_violations'] = 5 - adherent_count
    
    return results

def _get_empty_principles_result(successful=True):
    """Return default results for empty class data"""
    if successful:
        return {
            'SRP': {'name': 'Single Responsibility Principle', 'adherent': True, 'score': 100, 'violations': [], 'adherent_classes': [], 'description': 'Classes should have only one reason to change and one responsibility.', 'recommendations': []},
            'OCP': {'name': 'Open/Closed Principle', 'adherent': True, 'score': 100, 'violations': [], 'adherent_patterns': [], 'description': 'Classes should be open for extension but closed for modification.', 'recommendations': []},
            'LSP': {'name': 'Liskov Substitution Principle', 'adherent': True, 'score': 100, 'violations': [], 'inheritance_chains': [], 'description': 'Derived classes must be substitutable for their base classes.', 'recommendations': []},
            'ISP': {'name': 'Interface Segregation Principle', 'adherent': True, 'score': 100, 'violations': [], 'well_designed_interfaces': [], 'description': 'Clients should not be forced to depend on methods they do not use.', 'recommendations': []},
            'DIP': {'name': 'Dependency Inversion Principle', 'adherent': True, 'score': 100, 'violations': [], 'good_practices': [], 'abstract_dependencies': 0, 'concrete_dependencies': 0, 'description': 'High-level modules should not depend on low-level modules. Both should depend on abstractions.', 'recommendations': []}
        }
    else:
        return {
            'SRP': {'name': 'Single Responsibility Principle', 'adherent': False, 'score': 0, 'violations': [{'issue': 'No classes found to analyze', 'severity': 'high'}], 'adherent_classes': [], 'description': 'Classes should have only one reason to change and one responsibility.', 'recommendations': ['Ensure UML extraction identifies classes properly']},
            'OCP': {'name': 'Open/Closed Principle', 'adherent': False, 'score': 0, 'violations': [{'issue': 'No classes found to analyze', 'severity': 'high'}], 'adherent_patterns': [], 'description': 'Classes should be open for extension but closed for modification.', 'recommendations': ['Ensure UML extraction identifies classes properly']},
            'LSP': {'name': 'Liskov Substitution Principle', 'adherent': False, 'score': 0, 'violations': [{'issue': 'No classes found to analyze', 'severity': 'high'}], 'inheritance_chains': [], 'description': 'Derived classes must be substitutable for their base classes.', 'recommendations': ['Ensure UML extraction identifies classes properly']},
            'ISP': {'name': 'Interface Segregation Principle', 'adherent': False, 'score': 0, 'violations': [{'issue': 'No classes found to analyze', 'severity': 'high'}], 'well_designed_interfaces': [], 'description': 'Clients should not be forced to depend on methods they do not use.', 'recommendations': ['Ensure UML extraction identifies classes properly']},
            'DIP': {'name': 'Dependency Inversion Principle', 'adherent': False, 'score': 0, 'violations': [{'issue': 'No classes found to analyze', 'severity': 'high'}], 'good_practices': [], 'abstract_dependencies': 0, 'concrete_dependencies': 0, 'description': 'High-level modules should not depend on low-level modules. Both should depend on abstractions.', 'recommendations': ['Ensure UML extraction identifies classes properly']}
        }

def analyze_srp_optimized(classes: List[Dict]) -> Dict[str, Any]:
    """Optimized SRP analysis"""
    violations = []
    adherent_classes = []
    
    # Pre-compile patterns for better performance
    data_keywords = {'get', 'set', 'data', 'store', 'save', 'load'}
    ui_keywords = {'display', 'show', 'render', 'view', 'ui', 'gui'}
    logic_keywords = {'calculate', 'process', 'compute', 'validate', 'check'}
    
    for cls in classes:
        methods = cls.get('methods', [])
        class_name = cls.get('name', 'Unknown')
        
        # Quick check for method count
        if len(methods) > 10:
            violations.append({
                'class': class_name,
                'issue': f'Has {len(methods)} methods (threshold: 10)',
                'severity': 'high'
            })
            continue
        
        # Optimized concern detection using sets
        method_names_lower = [m.lower() for m in methods]
        
        data_methods = sum(1 for m in method_names_lower if any(k in m for k in data_keywords))
        ui_methods = sum(1 for m in method_names_lower if any(k in m for k in ui_keywords))
        logic_methods = sum(1 for m in method_names_lower if any(k in m for k in logic_keywords))
        
        concerns = sum(1 for count in [data_methods, ui_methods, logic_methods] if count > 0)
        
        if concerns > 1:
            violations.append({
                'class': class_name,
                'issue': f'Mixed concerns detected: data({data_methods}), UI({ui_methods}), logic({logic_methods})',
                'severity': 'medium'
            })
        else:
            adherent_classes.append(class_name)
    
    return {
        'name': 'Single Responsibility Principle',
        'adherent': len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 20)),
        'violations': violations,
        'adherent_classes': adherent_classes,
        'description': 'Classes should have only one reason to change and one responsibility.',
        'recommendations': [
            'Split classes with multiple concerns into separate classes',
            'Keep method count reasonable (under 10)',
            'Separate data access, business logic, and presentation concerns'
        ]
    }

def analyze_srp(classes: List[Dict]) -> Dict[str, Any]:
    """
    Single Responsibility Principle: A class should have only one reason to change
    Heuristic: Classes with too many methods or mixed concerns violate SRP
    """
    violations = []
    adherent_classes = []
    
    for cls in classes:
        methods = cls.get('methods', [])
        attributes = cls.get('attributes', [])
        
        # Check if class has too many methods (threshold: 10)
        if len(methods) > 10:
            violations.append({
                'class': cls.get('name', 'Unknown'),
                'issue': f'Has {len(methods)} methods (threshold: 10)',
                'severity': 'high'
            })
        
        # Check for mixed data/behavior concerns
        has_data = len(attributes) > 0
        has_behavior = len(methods) > 0
        
        # Look for mixed concerns in method names
        data_methods = [m for m in methods if any(keyword in m.lower() for keyword in ['get', 'set', 'data', 'store', 'save', 'load'])]
        ui_methods = [m for m in methods if any(keyword in m.lower() for keyword in ['display', 'show', 'render', 'view', 'ui', 'gui'])]
        logic_methods = [m for m in methods if any(keyword in m.lower() for keyword in ['calculate', 'process', 'compute', 'validate', 'check'])]
        
        concerns = 0
        if data_methods: concerns += 1
        if ui_methods: concerns += 1
        if logic_methods: concerns += 1
        
        if concerns > 1:
            violations.append({
                'class': cls.get('name', 'Unknown'),
                'issue': f'Mixed concerns detected: data({len(data_methods)}), UI({len(ui_methods)}), logic({len(logic_methods)})',
                'severity': 'medium'
            })
        else:
            adherent_classes.append(cls.get('name', 'Unknown'))
    
    return {
        'name': 'Single Responsibility Principle',
        'adherent': len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 20)),
        'violations': violations,
        'adherent_classes': adherent_classes,
        'description': 'Classes should have only one reason to change and one responsibility.',
        'recommendations': [
            'Split classes with multiple concerns into separate classes',
            'Keep method count reasonable (under 10)',
            'Separate data access, business logic, and presentation concerns'
        ]
    }

def analyze_ocp_optimized(classes: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
    """Optimized OCP analysis"""
    violations = []
    adherent_patterns = []
    
    # Pre-filter inheritance relationships - handle both UML formats
    inheritance_relationships = []
    for r in relationships:
        rel_type = r.get('type', '').lower()
        if rel_type in ['inheritance', 'generalization', 'extends']:
            inheritance_relationships.append(r)
    
    # Pre-compile keywords for efficiency
    switch_keywords = {'switch', 'case', 'instanceof', 'typeof'}
    abstract_keywords = {'abstract', 'virtual'}
    
    # Quick check for abstract classes
    abstract_classes = [
        cls.get('name', 'Unknown') for cls in classes
        if any(any(keyword in method.lower() for keyword in abstract_keywords) 
               for method in cls.get('methods', []))
    ]
    
    # Check for extensibility violations
    for cls in classes:
        class_name = cls.get('name', 'Unknown')
        methods = cls.get('methods', [])
        
        # Check for hard-coded patterns
        if any(any(keyword in method.lower() for keyword in switch_keywords) 
               for method in methods):
            violations.append({
                'class': class_name,
                'issue': 'Potential switch/case statements that may need modification for new types',
                'severity': 'medium'
            })
    
    # Positive indicators
    if inheritance_relationships:
        adherent_patterns.append(f'Found {len(inheritance_relationships)} inheritance relationships enabling extension')
    
    if abstract_classes:
        adherent_patterns.append(f'Abstract classes/interfaces found: {", ".join(abstract_classes)}')
    
    return {
        'name': 'Open/Closed Principle',
        'adherent': len(violations) == 0 and (len(inheritance_relationships) > 0 or len(abstract_classes) > 0),
        'score': max(0, 100 - (len(violations) * 25) + (len(adherent_patterns) * 15)),
        'violations': violations,
        'adherent_patterns': adherent_patterns,
        'description': 'Classes should be open for extension but closed for modification.',
        'recommendations': [
            'Use inheritance and polymorphism for extensibility',
            'Define abstract base classes or interfaces',
            'Avoid hard-coded switch statements for type checking'
        ]
    }

def analyze_lsp_optimized(classes: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
    """Optimized LSP analysis"""
    violations = []
    # Handle both UML formats for inheritance
    inheritance_relationships = []
    for r in relationships:
        rel_type = r.get('type', '').lower()
        if rel_type in ['inheritance', 'generalization', 'extends']:
            inheritance_relationships.append(r)
    inheritance_chains = []
    
    # Create class lookup for efficiency
    class_lookup = {cls.get('name'): cls for cls in classes}
    
    for rel in inheritance_relationships:
        # Handle both 'from'/'to' and 'source_class'/'target_class' formats
        parent = rel.get('target_class', '') or rel.get('to', '')
        child = rel.get('source_class', '') or rel.get('from', '')
        if parent and child:
            inheritance_chains.append(f'{child} → {parent}')
        
        parent_class = class_lookup.get(parent)
        child_class = class_lookup.get(child)
        
        if parent_class and child_class:
            parent_methods = len(parent_class.get('methods', []))
            child_methods = len(child_class.get('methods', []))
            
            if child_methods > parent_methods * 2:  # Optimized threshold check
                violations.append({
                    'classes': f'{child} → {parent}',
                    'issue': f'Child class has significantly more methods than parent ({child_methods - parent_methods} extra)',
                    'severity': 'medium'
                })
    
    return {
        'name': 'Liskov Substitution Principle',
        'adherent': len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 30)),
        'violations': violations,
        'inheritance_chains': inheritance_chains,
        'description': 'Derived classes must be substitutable for their base classes.',
        'recommendations': [
            'Ensure child classes can replace parent classes without breaking functionality',
            'Maintain behavioral contracts in inheritance hierarchies'
        ]
    }

def analyze_isp_optimized(classes: List[Dict]) -> Dict[str, Any]:
    """Optimized ISP analysis"""
    violations = []
    well_designed_interfaces = []
    
    # Pre-define category keywords
    categories = {
        'data': {'get', 'set', 'data', 'store', 'load'},
        'ui': {'display', 'show', 'render', 'view'},
        'calculation': {'calculate', 'compute', 'process'},
        'validation': {'validate', 'check', 'verify'},
        'io': {'read', 'write', 'save', 'load', 'file', 'io'}
    }
    
    for cls in classes:
        class_name = cls.get('name', 'Unknown')
        methods = cls.get('methods', [])
        
        if len(methods) > 8:
            violations.append({
                'class': class_name,
                'issue': f'Large interface with {len(methods)} methods (threshold: 8)',
                'severity': 'medium'
            })
            continue
        
        # Quick category counting
        method_names_lower = [m.lower() for m in methods]
        active_categories = sum(
            1 for category_keywords in categories.values()
            if any(any(keyword in method for keyword in category_keywords) 
                   for method in method_names_lower)
        )
        
        if active_categories > 2:
            violations.append({
                'class': class_name,
                'issue': f'Interface mixes {active_categories} different concerns',
                'severity': 'high'
            })
        elif len(methods) <= 5 and active_categories <= 1:
            well_designed_interfaces.append(class_name)
    
    return {
        'name': 'Interface Segregation Principle',
        'adherent': len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 25) + (len(well_designed_interfaces) * 10)),
        'violations': violations,
        'well_designed_interfaces': well_designed_interfaces,
        'description': 'Clients should not be forced to depend on methods they do not use.',
        'recommendations': [
            'Split large interfaces into smaller, focused ones',
            'Keep interfaces cohesive and single-purpose'
        ]
    }

def analyze_dip_optimized(classes: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
    """Optimized DIP analysis"""
    violations = []
    good_practices = []
    
    # Pre-filter composition relationships - handle various relationship types
    composition_relationships = []
    for r in relationships:
        rel_type = r.get('type', '').lower()
        if rel_type in ['composition', 'association', 'aggregation', 'uses', 'depends']:
            composition_relationships.append(r)
    
    # Quick abstract class detection
    abstract_indicators = set()
    instantiation_keywords = {'new ', 'create', 'instantiate'}
    
    for cls in classes:
        class_name = cls.get('name', 'Unknown')
        methods = cls.get('methods', [])
        
        # Check for abstract indicators
        if (class_name.startswith('I') and len(class_name) > 1 and class_name[1].isupper()) or \
           'interface' in class_name.lower() or 'abstract' in class_name.lower():
            abstract_indicators.add(class_name)
        
        # Check for instantiation patterns
        if any(any(keyword in method.lower() for keyword in instantiation_keywords) 
               for method in methods):
            violations.append({
                'class': class_name,
                'issue': 'Potential direct instantiation of concrete classes',
                'severity': 'medium'
            })
    
    # Count dependencies - handle both UML formats
    abstract_dependencies = 0
    for rel in composition_relationships:
        target = rel.get('target_class', '') or rel.get('to', '')
        if target in abstract_indicators:
            abstract_dependencies += 1
    
    concrete_dependencies = len(composition_relationships) - abstract_dependencies
    
    for target in abstract_indicators:
        if any((rel.get('target_class', '') or rel.get('to', '')) == target for rel in composition_relationships):
            good_practices.append(f'Depends on abstraction: {target}')
    
    return {
        'name': 'Dependency Inversion Principle',
        'adherent': abstract_dependencies > concrete_dependencies and len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 20) - (concrete_dependencies * 10) + (abstract_dependencies * 15)),
        'violations': violations,
        'good_practices': good_practices,
        'abstract_dependencies': abstract_dependencies,
        'concrete_dependencies': concrete_dependencies,
        'description': 'High-level modules should not depend on low-level modules. Both should depend on abstractions.',
        'recommendations': [
            'Depend on interfaces rather than concrete classes',
            'Use dependency injection patterns'
        ]
    }

def analyze_ocp(classes: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
    """
    Open/Closed Principle: Software entities should be open for extension but closed for modification
    """
    violations = []
    adherent_patterns = []
    
    # Look for inheritance hierarchies (good for OCP)
    inheritance_relationships = [r for r in relationships if r.get('type') == 'inheritance']
    
    # Look for abstract classes or interfaces
    abstract_classes = []
    for cls in classes:
        methods = cls.get('methods', [])
        if any('abstract' in method.lower() or 'virtual' in method.lower() for method in methods):
            abstract_classes.append(cls.get('name', 'Unknown'))
    
    # Check for extensibility patterns
    for cls in classes:
        class_name = cls.get('name', 'Unknown')
        methods = cls.get('methods', [])
        
        # Check for hard-coded switch statements or if-else chains
        if any(keyword in method.lower() for method in methods for keyword in ['switch', 'case', 'instanceof', 'typeof']):
            violations.append({
                'class': class_name,
                'issue': 'Potential switch/case statements that may need modification for new types',
                'severity': 'medium'
            })
    
    # Positive indicators
    if inheritance_relationships:
        adherent_patterns.append(f'Found {len(inheritance_relationships)} inheritance relationships enabling extension')
    
    if abstract_classes:
        adherent_patterns.append(f'Abstract classes/interfaces found: {", ".join(abstract_classes)}')
    
    return {
        'name': 'Open/Closed Principle',
        'adherent': len(violations) == 0 and (len(inheritance_relationships) > 0 or len(abstract_classes) > 0),
        'score': max(0, 100 - (len(violations) * 25) + (len(adherent_patterns) * 15)),
        'violations': violations,
        'adherent_patterns': adherent_patterns,
        'description': 'Classes should be open for extension but closed for modification.',
        'recommendations': [
            'Use inheritance and polymorphism for extensibility',
            'Define abstract base classes or interfaces',
            'Avoid hard-coded switch statements for type checking',
            'Use strategy pattern for varying behaviors'
        ]
    }

def analyze_lsp(classes: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
    """
    Liskov Substitution Principle: Objects of a superclass should be replaceable with objects of subclasses
    """
    violations = []
    inheritance_chains = []
    
    # Find inheritance relationships
    inheritance_relationships = [r for r in relationships if r.get('type') == 'inheritance']
    
    for rel in inheritance_relationships:
        parent = rel.get('from', '')
        child = rel.get('to', '')
        inheritance_chains.append(f'{child} → {parent}')
        
        # Find parent and child class details
        parent_class = next((c for c in classes if c.get('name') == parent), None)
        child_class = next((c for c in classes if c.get('name') == child), None)
        
        if parent_class and child_class:
            parent_methods = set(parent_class.get('methods', []))
            child_methods = set(child_class.get('methods', []))
            
            # Check if child has methods that parent doesn't (potential LSP violation indicator)
            extra_methods = child_methods - parent_methods
            if len(extra_methods) > len(parent_methods):
                violations.append({
                    'classes': f'{child} → {parent}',
                    'issue': f'Child class has significantly more methods than parent ({len(extra_methods)} extra)',
                    'severity': 'medium'
                })
    
    return {
        'name': 'Liskov Substitution Principle',
        'adherent': len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 30)),
        'violations': violations,
        'inheritance_chains': inheritance_chains,
        'description': 'Derived classes must be substitutable for their base classes.',
        'recommendations': [
            'Ensure child classes can replace parent classes without breaking functionality',
            'Avoid strengthening preconditions in child classes',
            'Avoid weakening postconditions in child classes',
            'Maintain behavioral contracts in inheritance hierarchies'
        ]
    }

def analyze_isp(classes: List[Dict]) -> Dict[str, Any]:
    """
    Interface Segregation Principle: No client should be forced to depend on methods it does not use
    """
    violations = []
    well_designed_interfaces = []
    
    for cls in classes:
        class_name = cls.get('name', 'Unknown')
        methods = cls.get('methods', [])
        
        # Check for large interfaces (too many methods)
        if len(methods) > 8:
            violations.append({
                'class': class_name,
                'issue': f'Large interface with {len(methods)} methods (threshold: 8)',
                'severity': 'medium'
            })
        
        # Check for unrelated methods in the same interface
        method_categories = {
            'data': [m for m in methods if any(k in m.lower() for k in ['get', 'set', 'data', 'store', 'load'])],
            'ui': [m for m in methods if any(k in m.lower() for k in ['display', 'show', 'render', 'view'])],
            'calculation': [m for m in methods if any(k in m.lower() for k in ['calculate', 'compute', 'process'])],
            'validation': [m for m in methods if any(k in m.lower() for k in ['validate', 'check', 'verify'])],
            'io': [m for m in methods if any(k in m.lower() for k in ['read', 'write', 'save', 'load', 'file', 'io'])]
        }
        
        active_categories = sum(1 for cat in method_categories.values() if cat)
        
        if active_categories > 2:
            violations.append({
                'class': class_name,
                'issue': f'Interface mixes {active_categories} different concerns',
                'severity': 'high'
            })
        elif len(methods) <= 5 and active_categories <= 1:
            well_designed_interfaces.append(class_name)
    
    return {
        'name': 'Interface Segregation Principle',
        'adherent': len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 25) + (len(well_designed_interfaces) * 10)),
        'violations': violations,
        'well_designed_interfaces': well_designed_interfaces,
        'description': 'Clients should not be forced to depend on methods they do not use.',
        'recommendations': [
            'Split large interfaces into smaller, focused ones',
            'Group related methods together',
            'Keep interfaces cohesive and single-purpose',
            'Consider composition over large inheritance hierarchies'
        ]
    }

def analyze_dip(classes: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
    """
    Dependency Inversion Principle: Depend on abstractions, not concretions
    """
    violations = []
    good_practices = []
    
    # Look for composition/association relationships
    composition_relationships = [r for r in relationships if r.get('type') in ['composition', 'association', 'aggregation']]
    
    # Check for potential abstract dependencies
    abstract_indicators = []
    for cls in classes:
        class_name = cls.get('name', 'Unknown')
        methods = cls.get('methods', [])
        
        # Look for interface-like naming or abstract methods
        if (class_name.startswith('I') and len(class_name) > 1 and class_name[1].isupper()) or \
           'interface' in class_name.lower() or \
           'abstract' in class_name.lower() or \
           any('abstract' in method.lower() for method in methods):
            abstract_indicators.append(class_name)
    
    # Analyze dependencies
    concrete_dependencies = 0
    abstract_dependencies = 0
    
    for rel in composition_relationships:
        target = rel.get('to', '')
        if target in abstract_indicators:
            abstract_dependencies += 1
            good_practices.append(f'Depends on abstraction: {target}')
        else:
            concrete_dependencies += 1
    
    # Check for high coupling indicators
    for cls in classes:
        methods = cls.get('methods', [])
        # Look for direct instantiation patterns
        if any(keyword in method.lower() for method in methods for keyword in ['new ', 'create', 'instantiate']):
            violations.append({
                'class': cls.get('name', 'Unknown'),
                'issue': 'Potential direct instantiation of concrete classes',
                'severity': 'medium'
            })
    
    return {
        'name': 'Dependency Inversion Principle',
        'adherent': abstract_dependencies > concrete_dependencies and len(violations) == 0,
        'score': max(0, 100 - (len(violations) * 20) - (concrete_dependencies * 10) + (abstract_dependencies * 15)),
        'violations': violations,
        'good_practices': good_practices,
        'abstract_dependencies': abstract_dependencies,
        'concrete_dependencies': concrete_dependencies,
        'description': 'High-level modules should not depend on low-level modules. Both should depend on abstractions.',
        'recommendations': [
            'Depend on interfaces rather than concrete classes',
            'Use dependency injection patterns',
            'Create abstractions for external dependencies',
            'Invert control flow using interfaces and abstract classes'
        ]
    }

def format_solid_analysis_report(analysis_results: Dict[str, Any]) -> str:
    """
    Format SOLID analysis results into a readable report
    """
    if 'error' in analysis_results:
        return f"Error: {analysis_results['error']}"
    
    report = f"""
SOLID Principles Analysis Report
================================

Overall Score: {analysis_results['overall_score']:.1f}%
Adherences: {analysis_results['total_adherences']}/5
Violations: {analysis_results['total_violations']}/5

"""
    
    for principle_key, principle_data in analysis_results['principles'].items():
        status = "✅ ADHERED" if principle_data['adherent'] else "❌ VIOLATED"
        report += f"\n{principle_key} - {principle_data['name']}: {status}\n"
        report += f"Score: {principle_data['score']:.1f}%\n"
        report += f"Description: {principle_data['description']}\n"
        
        if principle_data['violations']:
            report += "Violations:\n"
            for violation in principle_data['violations']:
                report += f"  • {violation.get('class', 'Unknown')}: {violation.get('issue', 'No details')}\n"
        
        if 'adherent_classes' in principle_data and principle_data['adherent_classes']:
            report += f"Well-designed classes: {', '.join(principle_data['adherent_classes'])}\n"
        
        if 'recommendations' in principle_data:
            report += "Recommendations:\n"
            for rec in principle_data['recommendations'][:2]:  # Show top 2 recommendations
                report += f"  • {rec}\n"
        
        report += "\n" + "-" * 50 + "\n"
    
    return report 