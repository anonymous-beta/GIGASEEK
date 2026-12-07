"""
GIGASEEK Web Interface
Demon-themed web UI with REST API
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from datetime import datetime

from flask import Flask, render_template, request, jsonify, send_from_directory, abort
from flask_socketio import SocketIO, emit, join_room, leave_room
import threading
import queue

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from gigaseek.core.engine import GigaseekEngine, ScanProgress, ScanResult
from gigaseek.config import Config


# Global engine instance
engine: Optional[GigaseekEngine] = None
engine_lock = threading.Lock()
scan_queue = queue.Queue()
active_scans: Dict[str, Dict] = {}


def create_app():
    """Create Flask app"""
    app = Flask(__name__,
                template_folder=str(Path(__file__).parent / "templates"),
                static_folder=str(Path(__file__).parent / "static"))
    app.config['SECRET_KEY'] = 'gigaseek-demon-key-anonymous-beta'
    app.config['JSON_SORT_KEYS'] = False
    
    socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')
    
    # Initialize engine
    global engine
    with engine_lock:
        if engine is None:
            engine = GigaseekEngine()
            # Start engine in background
            def init_engine():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(engine.start())
            
            init_thread = threading.Thread(target=init_engine)
            init_thread.start()
            init_thread.join(timeout=30)
    
    # ============= ROUTES =============
    
    @app.route('/')
    def index():
        """Main page"""
        return render_template('index.html')
    
    @app.route('/scan')
    def scan_page():
        """Scan page"""
        return render_template('scan.html')
    
    @app.route('/results/<int:target_id>')
    def results_page(target_id: int):
        """Results page"""
        return render_template('results.html', target_id=target_id)
    
    @app.route('/api/status')
    def api_status():
        """API status"""
        return jsonify({
            "status": "online",
            "framework": "GIGASEEK",
            "version": "1.0.0",
            "creator": "Anonymous-beta",
            "theme": "demon",
            "timestamp": datetime.now().isoformat(),
        })
    
    @app.route('/api/scan', methods=['POST'])
    def api_scan():
        """Start a scan"""
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        target_type = data.get('type', 'username')
        target = data.get('target', '')
        deep = data.get('deep', False)
        modules = data.get('modules', None)
        
        if not target:
            return jsonify({"error": "No target provided"}), 400
        
        # Generate scan ID
        scan_id = f"{target_type}_{target}_{int(datetime.now().timestamp())}"
        
        # Queue scan
        scan_queue.put({
            'scan_id': scan_id,
            'target_type': target_type,
            'target': target,
            'deep': deep,
            'modules': modules,
        })
        
        # Start scan in background
        def run_scan():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                active_scans[scan_id] = {
                    'status': 'running',
                    'progress': 0,
                    'findings': 0,
                    'started_at': datetime.now().isoformat(),
                }
                
                # Emit progress updates
                def progress_callback(progress: ScanProgress):
                    socketio.emit('scan_progress', {
                        'scan_id': scan_id,
                        'progress': progress,
                    }, room=scan_id)
                
                engine.register_progress_callback(progress_callback)
                
                # Run scan
                results = loop.run_until_complete(
                    engine.scan(target_type, target, modules=modules, deep=deep)
                )
                
                # Update status
                total_findings = sum(r.findings_count for r in results)
                active_scans[scan_id]['status'] = 'completed'
                active_scans[scan_id]['progress'] = 100
                active_scans[scan_id]['findings'] = total_findings
                active_scans[scan_id]['completed_at'] = datetime.now().isoformat()
                
                # Emit completion
                socketio.emit('scan_complete', {
                    'scan_id': scan_id,
                    'results': [
                        {
                            'module': r.module,
                            'findings_count': r.findings_count,
                            'duration': r.duration,
                            'error': r.error,
                        }
                        for r in results
                    ],
                    'total_findings': total_findings,
                }, room=scan_id)
                
            except Exception as e:
                active_scans[scan_id]['status'] = 'failed'
                active_scans[scan_id]['error'] = str(e)
                
                socketio.emit('scan_error', {
                    'scan_id': scan_id,
                    'error': str(e),
                }, room=scan_id)
            
            finally:
                loop.close()
        
        scan_thread = threading.Thread(target=run_scan)
        scan_thread.start()
        
        return jsonify({
            "scan_id": scan_id,
            "status": "started",
            "target": target,
            "type": target_type,
        })
    
    @app.route('/api/scan/<scan_id>')
    def api_scan_status(scan_id: str):
        """Get scan status"""
        if scan_id not in active_scans:
            return jsonify({"error": "Scan not found"}), 404
        
        return jsonify(active_scans[scan_id])
    
    @app.route('/api/results')
    def api_results():
        """Get all results"""
        # This would query the database
        return jsonify({
            "message": "Use /api/results/<target_id> for specific target results",
            "active_scans": list(active_scans.keys()),
        })
    
    @app.route('/api/stats')
    def api_stats():
        """Get statistics"""
        def get_stats():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                return loop.run_until_complete(engine.get_statistics())
            finally:
                loop.close()
        
        stats = get_stats()
        return jsonify(stats)
    
    @app.route('/api/modules')
    def api_modules():
        """Get loaded modules"""
        return jsonify({
            "modules": list(engine.module_instances.keys()) if engine else [],
        })
    
    # ============= WEBSOCKET EVENTS =============
    
    @socketio.on('connect')
    def handle_connect():
        """Handle client connection"""
        emit('connected', {'status': 'connected to GIGASEEK'})
    
    @socketio.on('join_scan')
    def handle_join_scan(data):
        """Join scan room for updates"""
        scan_id = data.get('scan_id')
        if scan_id:
            join_room(scan_id)
            emit('joined', {'scan_id': scan_id})
    
    @socketio.on('leave_scan')
    def handle_leave_scan(data):
        """Leave scan room"""
        scan_id = data.get('scan_id')
        if scan_id:
            leave_room(scan_id)
    
    return app, socketio


def run_web(host: str = '0.0.0.0', port: int = 6666, debug: bool = False):
    """Run web interface"""
    app, socketio = create_app()
    
    print(f"""
    ⛧ GIGASEEK Web Interface ⛧
    
    Creator: Anonymous-beta
    URL: http://{host}:{port}
    
    The demon awaits...
    """)
    
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)


if __name__ == '__main__':
    run_web()
