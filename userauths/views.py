from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
import json
import subprocess
import os
from pathlib import Path

from userauths.models import User, Profile
from userauths.forms import UserRegisterForm

# Create your views here.

def RegisterView(request, *args, **kwargs):
    if request.user.is_authenticated:
        messages.warning(request, f"Hey {request.user.username}, bạn đã đăng nhập rồi")
        return redirect('hotel:index')   

    # Check if this is ZK registration (AJAX with JSON)
    content_type = request.headers.get('Content-Type', '')
    if request.method == 'POST' and 'application/json' in content_type:
        try:
            data = json.loads(request.body)
            print(f"📥 Received registration data: {data}")  # Debug log
            
            full_name = data.get('full_name')
            username = data.get('username')
            email = data.get('email')
            phone = data.get('phone')
            zk_commitment = data.get('zk_commitment')
            department = data.get('department')  # From form dropdown
            zk_secret_hash = data.get('zk_secret_hash')  # Hash of secret (not actual secret)
            
            print(f"📋 Parsed - email: {email}, department: {department}")  # Debug log
            
            if not all([full_name, username, email, zk_commitment]):
                return JsonResponse({
                    'success': False,
                    'message': 'Thiếu thông tin bắt buộc'
                }, status=400)
            
            # Only extract department from email if not provided by form
            if not department and '@' in email:
                email_parts = email.split('@')
                if len(email_parts) > 1:
                    domain_parts = email_parts[1].split('.')
                    if len(domain_parts) > 0:
                        department = domain_parts[0]  # Get first part before first dot
            
            # Check if email already exists
            if User.objects.filter(email=email).exists():
                return JsonResponse({
                    'success': False,
                    'message': 'Email đã được sử dụng'
                }, status=400)
            
            # Create user with ZK commitment (no password needed!)
            user = User.objects.create(
                username=username,
                email=email,
                full_name=full_name,
                phone=phone,
                zk_commitment=zk_commitment,
                department=department,
                zk_secret_hash=zk_secret_hash or zk_commitment  # Use commitment as hash if not provided
            )
            # Set unusable password since we use ZK
            user.set_unusable_password()
            user.save()
            
            # Update profile
            profile = Profile.objects.get(user=user)
            profile.full_name = full_name
            profile.phone = phone
            profile.save()

            # Update Merkle tree for this department (tự động sync vào Merkle tree khi đăng ký)
            if department:
                from userauths.merkle_utils import update_merkle_tree
                try:
                    merkle_tree = update_merkle_tree(department)
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.info(f"✅ Auto-updated Merkle tree for {department} after registration. Root: {merkle_tree.root[:20]}...")
                    print(f"✅ User {email} đã được tự động thêm vào Merkle tree cho department {department}")
                except Exception as e:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"❌ Failed to update Merkle tree for {department}: {e}")
                    # Don't fail registration if Merkle update fails
            
            # Auto login after registration
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            
            return JsonResponse({
                'success': True,
                'message': 'Đăng ký thành công',
                'redirect': '/'
            })
            
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'message': 'Dữ liệu JSON không hợp lệ'
            }, status=400)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Lỗi: {str(e)}'
            }, status=500)

    # ZK is default - no fallback for non-ZK registration
    # If POST but not JSON, return error
    if request.method == 'POST':
        return JsonResponse({
            'success': False,
            'message': 'This system only supports Zero-Knowledge registration. Please use the ZK registration form.',
            'error': 'ZK_REQUIRED'
        }, status=400)
    
    # Render form for GET request
    return render(request, 'userauths/sign-up.html')

def LoginView(request):
    # if request.user.is_authenticated:
    #     return redirect('hotel:index')
    
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')

        try:
            user = User.objects.get(email=email)

            user = authenticate(request, email=email, password=password)

            if user is not None:
                login(request, user)
                messages.success(request, "Bạn đã đăng nhập")
                return redirect('hotel:index')
            else:
                messages.error(request, 'Username or password không tồn tại.')
        
        except:
            messages.error(request, 'Người dùng không tồn tại')

    return HttpResponseRedirect("/")

def verify_zk_proof(proof_data, public_signals_data, verification_key_path):
    """
    Verify ZK proof using snarkjs
    Returns True if proof is valid, False otherwise
    
    Args:
        proof_data: Dict với keys pi_a, pi_b, pi_c (arrays of strings)
        public_signals_data: List of strings (BigInt as strings)
        verification_key_path: Path to verification_key.json
    """
    try:
        # Tạo file tạm cho proof và public signals
        BASE_DIR = Path(__file__).resolve().parent.parent
        
        proof_file = BASE_DIR / 'temp_proof.json'
        signals_file = BASE_DIR / 'temp_signals.json'
        
        # Format proof theo chuẩn snarkjs
        # snarkjs expects: { "pi_a": [x, y], "pi_b": [[x1, x2], [y1, y2]], "pi_c": [x, y] }
        # Nhưng snarkjs có thể trả về 3 phần tử (thêm infinity point), chỉ lấy 2 phần tử đầu
        pi_a_raw = proof_data.get('pi_a', [])
        pi_b_raw = proof_data.get('pi_b', [])
        pi_c_raw = proof_data.get('pi_c', [])
        
        # Chỉ lấy 2 phần tử đầu cho pi_a và pi_c
        pi_a = pi_a_raw[:2] if isinstance(pi_a_raw, list) and len(pi_a_raw) >= 2 else pi_a_raw
        pi_c = pi_c_raw[:2] if isinstance(pi_c_raw, list) and len(pi_c_raw) >= 2 else pi_c_raw
        
        # pi_b phải là array of 2 arrays, mỗi array có 2 phần tử cho G2 point
        if isinstance(pi_b_raw, list):
            if len(pi_b_raw) >= 2:
                # Chỉ lấy 2 arrays đầu tiên
                pi_b = []
                for arr in pi_b_raw[:2]:
                    if isinstance(arr, list) and len(arr) >= 2:
                        pi_b.append(arr[:2])  # Chỉ lấy 2 phần tử đầu của mỗi array
                    else:
                        pi_b.append(arr)
            else:
                pi_b = pi_b_raw
        else:
            pi_b = pi_b_raw
        
        proof_json = {
            "pi_a": pi_a,
            "pi_b": pi_b,
            "pi_c": pi_c
        }
        
        # Format public signals - phải là array of strings
        if isinstance(public_signals_data, list):
            public_signals_json = [str(s) for s in public_signals_data]
        else:
            public_signals_json = [str(public_signals_data)]
        
        # Debug: Log format
        import logging
        logger = logging.getLogger(__name__)
        logger.debug(f"Proof pi_a length: {len(pi_a)}, pi_b length: {len(pi_b)}, pi_c length: {len(pi_c)}")
        logger.debug(f"Public signals: {public_signals_json}")
        
        with open(proof_file, 'w') as f:
            json.dump(proof_json, f)
        with open(signals_file, 'w') as f:
            json.dump(public_signals_json, f)
        
        # Check if verification key exists and is valid BEFORE running snarkjs
        if not verification_key_path.exists():
            error_msg = f"Verification key file does not exist: {verification_key_path}"
            logger.error(error_msg)
            return False
        
        # Try to read and validate verification key structure BEFORE running snarkjs
        try:
            with open(verification_key_path, 'r') as f:
                vkey_data = json.load(f)
                if 'nPublic' not in vkey_data:
                    error_msg = f"Verification key missing 'nPublic' field: {verification_key_path}"
                    logger.error(error_msg)
                    return False
                if 'IC' not in vkey_data:
                    error_msg = f"Verification key missing 'IC' field: {verification_key_path}"
                    logger.error(error_msg)
                    return False
                # Check if nPublic matches expected number of public signals
                expected_nPublic = len(public_signals_json)
                if vkey_data['nPublic'] != expected_nPublic:
                    error_msg = f"Verification key nPublic ({vkey_data['nPublic']}) does not match public signals count ({expected_nPublic})"
                    logger.error(error_msg)
                    return False
        except json.JSONDecodeError as e:
            error_msg = f"Verification key is not valid JSON: {verification_key_path}, error: {e}"
            logger.error(error_msg)
            return False
        except Exception as e:
            error_msg = f"Error reading verification key: {verification_key_path}, error: {e}"
            logger.error(error_msg)
            return False
        
        # Gọi snarkjs để verify
        # Format: snarkjs groth16 verify <verification_key.json> <public.json> <proof.json>
        # Trên Windows, thường cần dùng npx
        import shutil
        import platform
        
        # Tìm snarkjs command - ưu tiên npx trên Windows
        use_shell = False
        if platform.system() == 'Windows':
            # Trên Windows, dùng đường dẫn đầy đủ hoặc shell=True
            npx_path = shutil.which('npx')
            snarkjs_path = shutil.which('snarkjs')
            
            if npx_path:
                # Dùng đường dẫn đầy đủ của npx
                cmd = [npx_path, 'snarkjs', 'groth16', 'verify',
                       str(verification_key_path),
                       str(signals_file),
                       str(proof_file)]
            elif snarkjs_path:
                cmd = [snarkjs_path, 'groth16', 'verify',
                       str(verification_key_path),
                       str(signals_file),
                       str(proof_file)]
            else:
                # Fallback: dùng string command với shell=True
                cmd = f'npx snarkjs groth16 verify "{verification_key_path}" "{signals_file}" "{proof_file}"'
                use_shell = True
        else:
            # Linux/Mac - thử snarkjs trước, sau đó npx
            if shutil.which('snarkjs'):
                cmd = ['snarkjs', 'groth16', 'verify',
                       str(verification_key_path),
                       str(signals_file),
                       str(proof_file)]
            elif shutil.which('npx'):
                cmd = ['npx', 'snarkjs', 'groth16', 'verify',
                       str(verification_key_path),
                       str(signals_file),
                       str(proof_file)]
            else:
                raise FileNotFoundError("Không tìm thấy snarkjs. Vui lòng cài đặt: npm install -g snarkjs")
        
        # Debug: Log command
        import logging
        logger = logging.getLogger(__name__)
        logger.debug(f"Running command: {' '.join(cmd)}")
        logger.debug(f"Proof file content preview: {json.dumps(proof_json, indent=2)[:500]}")
        logger.debug(f"Public signals: {public_signals_json}")
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10,
            encoding='utf-8',
            errors='replace',
            shell=use_shell
        )
        
        # Kiểm tra kết quả
        stdout_text = result.stdout or ""
        stderr_text = result.stderr or ""
        
        # Debug: Log output
        logger.info(f"snarkjs verify return code: {result.returncode}")
        logger.info(f"snarkjs verify stdout: {repr(stdout_text)}")
        logger.info(f"snarkjs verify stderr: {repr(stderr_text)}")
        
        # snarkjs trả về "OK!" trong stdout khi verify thành công
        # Có thể có ANSI color codes, nên check cả với và không có
        # Remove ANSI escape codes để check
        import re
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        stdout_clean = ansi_escape.sub('', stdout_text)
        
        # Check nhiều cách để đảm bảo detect được "OK!"
        # snarkjs có thể trả về với format: "[32;22m[INFO] [39;1msnarkJS[0m: OK!"
        # Hoặc chỉ "OK!" hoặc "OK"
        stdout_lower = stdout_text.lower()
        stdout_clean_lower = stdout_clean.lower()
        
        is_valid = (
            result.returncode == 0 and 
            (
                "ok!" in stdout_text or 
                "ok!" in stdout_clean or 
                "ok!" in stdout_lower or
                "ok!" in stdout_clean_lower or
                "ok" in stdout_text or 
                "ok" in stdout_clean
            )
        )
        
        # Debug: Print để kiểm tra
        print(f"=== snarkjs verify result ===")
        print(f"Return code: {result.returncode}")
        print(f"STDOUT (raw): {repr(stdout_text)}")
        print(f"STDOUT (clean): {stdout_clean}")
        print(f"Is valid: {is_valid}")
        print(f"=============================")
        
        if not is_valid:
            error_msg = f"Proof verification failed. Return code: {result.returncode}\n"
            error_msg += f"STDOUT (raw): {repr(stdout_text)}\n"
            error_msg += f"STDOUT (clean): {stdout_clean}\n"
            error_msg += f"STDERR: {stderr_text}\n"
            error_msg += f"Proof file: {proof_file}\n"
            error_msg += f"Signals file: {signals_file}\n"
            error_msg += f"VKey file: {verification_key_path}"
            print(error_msg)
            # Log để debug
            import logging
            logger = logging.getLogger(__name__)
            logger.error(error_msg)
            # Giữ lại temp files để debug
        else:
            # Cleanup temp files chỉ khi thành công
            try:
                if proof_file.exists():
                    proof_file.unlink()
                if signals_file.exists():
                    signals_file.unlink()
            except:
                pass
        
        return is_valid
        
    except Exception as e:
        import logging
        import traceback
        logger = logging.getLogger(__name__)
        error_msg = f"Error verifying proof: {e}\n{traceback.format_exc()}"
        print(error_msg)
        logger.error(error_msg)
        # Giữ lại files để debug (không xóa)
        return False


def loginViewTemp(request):
    if request.user.is_authenticated:
        messages.warning(request, "Bạn đã đăng nhập rồi")
        return redirect('hotel:index')
    
    if request.method == 'POST':
        # Kiểm tra nếu có ZK proof (AJAX request)
        content_type = request.headers.get('Content-Type', '')
        if 'application/json' in content_type:
            try:
                data = json.loads(request.body)
                proof = data.get('proof')
                public_signals = data.get('publicSignals')
                email = data.get('email')
                role = data.get('role')  # Thêm role từ client
                
                if not proof or not public_signals or not email:
                    return JsonResponse({
                        'success': False,
                        'message': 'Thiếu thông tin proof hoặc email',
                        'error': 'MISSING_DATA'
                    }, status=400)
                
                # Get user and their commitment
                try:
                    user = User.objects.get(email=email)
                except User.DoesNotExist:
                    return JsonResponse({
                        'success': False,
                        'message': 'Người dùng không tồn tại'
                    }, status=404)
                
                # Check if user has ZK commitment (required for ZK-only system)
                if not user.zk_commitment:
                    return JsonResponse({
                        'success': False,
                        'message': 'User chưa có ZK commitment. Vui lòng đăng ký lại với Zero-Knowledge authentication.'
                    }, status=400)
                
                # Verify role matches user's department
                if role and user.department and role != user.department:
                    return JsonResponse({
                        'success': False,
                        'message': f'Role không khớp. User thuộc department: {user.department}, nhưng proof gửi role: {role}'
                    }, status=400)
                
                # Verify commitment from proof matches user's commitment
                # public_signals[0] = commitment, public_signals[1] = role, public_signals[2] = merkle_root
                if len(public_signals) < 3:
                    return JsonResponse({
                        'success': False,
                        'message': 'Public signals không hợp lệ. Cần có commitment, role, và merkle_root'
                    }, status=400)
                
                proof_commitment = str(public_signals[0])
                proof_role_number = int(public_signals[1])  # Role as number from circuit
                proof_merkle_root_number = str(public_signals[2])  # Merkle root as number from circuit
                
                if proof_commitment != user.zk_commitment:
                    return JsonResponse({
                        'success': False,
                        'message': 'Commitment không khớp'
                    }, status=400)
                
                # Get Merkle tree for user's department
                from userauths.models import MerkleTree
                from userauths.merkle_utils import simple_hash
                
                department = user.department or role
                if not department:
                    return JsonResponse({
                        'success': False,
                        'message': 'User không có department và không có role trong proof'
                    }, status=400)
                
                # Convert role string to number (same as frontend)
                def role_to_number(role_str):
                    if not role_str:
                        return 0
                    role_num = 0
                    for char in role_str:
                        role_num = (role_num * 31 + ord(char)) % 2147483647
                    return role_num
                
                # Verify role number matches
                expected_role_number = role_to_number(department)
                if proof_role_number != expected_role_number:
                    return JsonResponse({
                        'success': False,
                        'message': f'Role number không khớp. Expected: {expected_role_number}, Proof: {proof_role_number}'
                    }, status=400)
                
                try:
                    merkle_tree = MerkleTree.objects.get(department=department)
                    stored_root = merkle_tree.root
                except MerkleTree.DoesNotExist:
                    # Nếu chưa có Merkle tree, tạo mới
                    from userauths.merkle_utils import update_merkle_tree
                    merkle_tree = update_merkle_tree(department)
                    stored_root = merkle_tree.root
                
                # Convert stored root to number (same as frontend - using bn128 prime)
                def merkle_root_to_number(root_str):
                    if not root_str or root_str == '0':
                        return 0
                    hex_str = root_str[:10].replace(' ', '').replace('\n', '').replace('0x', '')
                    # Remove any non-hex characters
                    hex_str = ''.join(c for c in hex_str if c in '0123456789abcdefABCDEF')
                    if not hex_str:
                        return 0
                    try:
                        # bn128 prime used by snarkjs
                        bn128_prime = 21888242871839275222246405745257275088548364400416034343698204186575808495617
                        return int(hex_str, 16) % bn128_prime
                    except:
                        return 0
                
                # Verify Merkle root number matches
                expected_root_number = merkle_root_to_number(stored_root)
                proof_root_number = int(proof_merkle_root_number) if proof_merkle_root_number else 0
                if proof_root_number != expected_root_number:
                    return JsonResponse({
                        'success': False,
                        'message': f'Merkle root number không khớp. Stored: {stored_root[:20]}... (num: {expected_root_number}), Proof: {proof_root_number}'
                    }, status=400)
                
                # Verify user's commitment hash is in Merkle tree leaves
                commitment_hash = simple_hash(user.zk_commitment)
                if commitment_hash not in merkle_tree.leaves:
                    return JsonResponse({
                        'success': False,
                        'message': 'User commitment không có trong Merkle tree. Vui lòng sync Merkle tree.'
                    }, status=400)
                
                # Đường dẫn đến verification key (dùng role_auth circuit)
                BASE_DIR = Path(__file__).resolve().parent.parent
                # Try role_auth first, fallback to auth
                vkey_path = BASE_DIR / 'zk_circuits' / 'role_auth_verification_key.json'
                if not vkey_path.exists():
                    vkey_path = BASE_DIR / 'zk_circuits' / 'auth_verification_key.json'
                
                if not vkey_path.exists():
                    return JsonResponse({
                        'success': False,
                        'message': 'Verification key không tồn tại'
                    }, status=500)
                
                # Debug: Log proof và public signals
                import logging
                logger = logging.getLogger(__name__)
                logger.info(f"Received proof for email: {email}, role: {role}, department: {user.department}")
                logger.info(f"Public signals: {public_signals}")
                logger.info(f"Proof commitment: {proof_commitment}, User commitment: {user.zk_commitment}")
                logger.info(f"Proof Merkle root number: {proof_root_number}, Stored root: {stored_root} (num: {expected_root_number})")
                
                # Verify proof using snarkjs.groth16Verify
                try:
                    is_valid = verify_zk_proof(proof, public_signals, vkey_path)
                    logger.info(f"Proof verification result: {is_valid}")
                except Exception as e:
                    import traceback
                    logger = logging.getLogger(__name__)
                    error_trace = traceback.format_exc()
                    logger.error(f"Exception during proof verification: {e}")
                    logger.error(error_trace)
                    return JsonResponse({
                        'success': False,
                        'message': f'Lỗi khi verify proof: {str(e)}',
                        'error': 'VERIFICATION_EXCEPTION'
                    }, status=500)
                
                if is_valid:
                    # Login user without password check (proof already verified)
                    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                    
                    # Route to dashboard based on role/department
                    if user.department:
                        # Route to department-specific dashboard
                        redirect_url = f'/dashboard/?dept={user.department}'
                    else:
                        redirect_url = '/dashboard/'
                    
                    next_url = request.GET.get('next', redirect_url)
                    return JsonResponse({
                        'success': True,
                        'message': 'Đăng nhập thành công',
                        'redirect': next_url,
                        'role': user.department or role
                    })
                else:
                    # Log để debug và đọc error từ verify function
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"Proof verification failed for email: {email}")
                    logger.error(f"Public signals: {public_signals}")
                    logger.error(f"Proof keys: {list(proof.keys()) if isinstance(proof, dict) else 'Not a dict'}")
                    
                    # Đọc temp files để lấy error message chi tiết
                    error_detail = "Proof không hợp lệ."
                    verification_error = None
                    try:
                        BASE_DIR = Path(__file__).resolve().parent.parent
                        proof_file = BASE_DIR / 'temp_proof.json'
                        signals_file = BASE_DIR / 'temp_signals.json'
                        
                        if proof_file.exists():
                            with open(proof_file, 'r') as f:
                                proof_content = json.load(f)
                                logger.error(f"Proof file content: {json.dumps(proof_content, indent=2)[:1000]}")
                        if signals_file.exists():
                            with open(signals_file, 'r') as f:
                                signals_content = json.load(f)
                                logger.error(f"Signals file content: {signals_content}")
                        
                        # Thử verify lại để lấy error message
                        import subprocess
                        vkey_path = BASE_DIR / 'zk_circuits' / 'verification_key.json'
                        cmd = [
                            'snarkjs', 'groth16', 'verify',
                            str(vkey_path),
                            str(signals_file),
                            str(proof_file)
                        ]
                        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                        if result.returncode != 0:
                            verification_error = f"STDOUT: {result.stdout}\nSTDERR: {result.stderr}"
                            logger.error(f"Verification error: {verification_error}")
                    except Exception as e:
                        logger.error(f"Error reading temp files or verifying: {e}")
                        import traceback
                        logger.error(traceback.format_exc())
                    
                    # Trả về error message chi tiết hơn
                    error_message = error_detail
                    if verification_error:
                        error_message += f"\nChi tiết: {verification_error[:200]}"
                    
                    return JsonResponse({
                        'success': False,
                        'message': error_message,
                        'error': 'VERIFICATION_FAILED',
                        'debug': {
                            'proof_keys': list(proof.keys()) if isinstance(proof, dict) else 'Not a dict',
                            'public_signals_count': len(public_signals) if isinstance(public_signals, list) else 'N/A'
                        }
                    }, status=400)
                    
            except json.JSONDecodeError as e:
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"JSON decode error: {e}")
                logger.error(f"Request body: {request.body[:500]}")
                return JsonResponse({
                    'success': False,
                    'message': f'Dữ liệu JSON không hợp lệ: {str(e)}',
                    'error': 'JSON_DECODE_ERROR'
                }, status=400)
            except Exception as e:
                import logging
                import traceback
                logger = logging.getLogger(__name__)
                logger.error(f"Unexpected error in ZK login: {e}")
                logger.error(traceback.format_exc())
                return JsonResponse({
                    'success': False,
                    'message': f'Lỗi xử lý: {str(e)}',
                    'error': 'INTERNAL_ERROR'
                }, status=500)
        
        # ZK is default - no fallback for non-ZK login
        # If not JSON request, return error
        return JsonResponse({
            'success': False,
            'message': 'This system only supports Zero-Knowledge authentication. Please use the ZK login form.',
            'error': 'ZK_REQUIRED'
        }, status=400)

    return render(request, "userauths/sign-in.html")



def LogoutView(request):
    logout(request)
    messages.success(request, 'Bạn đã đăng xuất')
    return redirect("userauths:sign-in")

def view_merkle_data(request):
    """
    View để xem Merkle tree data từ database - giống như trong báo cáo
    Trả về thông tin đầy đủ từ database với links đến admin
    """
    from userauths.models import User, MerkleTree
    from django.urls import reverse
    
    # Get file path from query params
    file_type = request.GET.get('type', 'employees')  # employees or roots
    file_name = request.GET.get('file', 'employees_sales.json')
    
    try:
        if file_type == 'employees':
            # Parse department from filename: employees_sales.json -> sales
            # Special case: employees_all.json -> show all users without department
            if file_name == 'employees_all.json':
                # Get all users without department
                all_users = User.objects.filter(department__isnull=True).exclude(department='').order_by('email')
                department = None  # No specific department
            else:
                department = file_name.replace('employees_', '').replace('.json', '')
                # Get ALL users in this department (kể cả không có ZK commitment)
                all_users = User.objects.filter(department=department).order_by('email')
            
            # Get users with ZK commitment (should be in Merkle tree)
            users_with_zk = all_users.filter(zk_commitment__isnull=False)
            
            # Get Merkle tree để check users nào đã có trong tree
            merkle_email_hashes = set()
            if department:  # Only check Merkle tree if we have a department
                try:
                    merkle_tree = MerkleTree.objects.get(department=department)
                    # Get list of email hashes in Merkle tree
                    merkle_email_hashes = set(merkle_tree.emails) if merkle_tree.emails else set()
                except MerkleTree.DoesNotExist:
                    merkle_email_hashes = set()
            
            # Format as employees JSON với thông tin đầy đủ từ database
            employees = []
            
            for user in all_users:
                # Check if user is in Merkle tree (by checking if email hash exists)
                from userauths.merkle_utils import simple_hash
                user_email_hash = simple_hash(user.email)
                in_merkle = user_email_hash in merkle_email_hashes if merkle_email_hashes else False
                
                # If user has ZK commitment, they should be in Merkle tree
                has_zk = user.zk_commitment is not None and user.zk_commitment != ''
                
                employees.append({
                    'email': user.email,
                    'secret': user.zk_secret_hash or user.zk_commitment or '*** (Chưa có ZK commitment)',
                    'full_name': user.full_name or user.username or '',
                    'username': user.username or '',
                    'phone': user.phone or '',
                    'department': user.department or '',
                    'zk_commitment': user.zk_commitment or '',
                    'user_id': user.id,
                    'created_at': user.date_joined.isoformat() if user.date_joined else None,
                    'in_merkle_tree': in_merkle and has_zk,  # In Merkle tree if has ZK and email hash matches
                    'has_zk': has_zk,
                    'needs_sync': has_zk and not in_merkle  # Needs sync if has ZK but not in Merkle tree
                })
            
            data = employees
            if department:
                file_path = f"data > employees > {file_name}"
            else:
                file_path = f"data > employees > {file_name} (All users without department)"
            
        elif file_type == 'roots':
            # Parse department from filename: sales.json -> sales
            department = file_name.replace('.json', '')
            
            # Get Merkle tree from database
            try:
                merkle_tree = MerkleTree.objects.get(department=department)
                data = {
                    'root': merkle_tree.root,
                    'leaves': merkle_tree.leaves,
                    'emails': merkle_tree.emails
                }
            except MerkleTree.DoesNotExist:
                # Return empty structure if not found
                data = {
                    'root': '0',
                    'leaves': [],
                    'emails': []
                }
            
            file_path = f"data > roots > {file_name}"
        else:
            return JsonResponse({'error': 'Invalid type'}, status=400)
        
        # Add metadata for database links
        response_data = {
            'success': True,
            'data': data,
            'file_path': file_path,
            'file_name': file_name,
            'source': 'database',  # Indicate data comes from database
            'total_records': len(data) if isinstance(data, list) else (len(data.get('leaves', [])) if isinstance(data, dict) else 0)
        }
        
        # Add admin links and sync info for employees
        if file_type == 'employees' and isinstance(data, list):
            response_data['admin_base_url'] = '/admin/userauths/user/'
            
            # Count users in/out of Merkle tree
            users_in_merkle = sum(1 for u in data if u.get('in_merkle_tree', False))
            users_with_zk_not_in_merkle = sum(1 for u in data if u.get('has_zk', False) and not u.get('in_merkle_tree', False))
            users_without_zk = sum(1 for u in data if not u.get('has_zk', True))
            
            response_data['merkle_stats'] = {
                'total_users': len(data),
                'in_merkle_tree': users_in_merkle,
                'not_in_merkle_tree': users_with_zk_not_in_merkle,  # Only count users with ZK but not in Merkle
                'without_zk': users_without_zk,
                'with_zk_not_in_merkle': users_with_zk_not_in_merkle,
                'needs_sync': users_with_zk_not_in_merkle > 0  # Only needs sync if has ZK but not in Merkle
            }
        
        return JsonResponse(response_data)
    except Exception as e:
        import traceback
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in view_merkle_data: {e}\n{traceback.format_exc()}")
        return JsonResponse({'error': str(e)}, status=500)

def list_merkle_files(request):
    """
    List tất cả các file JSON từ database
    """
    from userauths.models import User, MerkleTree
    
    files = {
        'employees': [],
        'roots': []
    }
    
    try:
        # List employees files - get unique departments from ALL users (kể cả không có ZK commitment)
        departments = User.objects.filter(
            department__isnull=False
        ).exclude(department='').values_list('department', flat=True).distinct()
        
        for dept in departments:
            if dept:
                files['employees'].append(f'employees_{dept}.json')
        
        # Also add "all_users.json" để xem tất cả users không có department
        users_without_dept = User.objects.filter(department__isnull=True).exclude(department='')
        if users_without_dept.exists():
            files['employees'].append('employees_all.json')
        
        # List roots files - get all MerkleTree departments
        merkle_trees = MerkleTree.objects.all()
        for mt in merkle_trees:
            files['roots'].append(f'{mt.department}.json')
        
        # If no roots, add sample files for demo
        if not files['roots']:
            sample_depts = ['sales', 'it', 'hr', 'finance']
            for dept in sample_depts:
                if MerkleTree.objects.filter(department=dept).exists():
                    files['roots'].append(f'{dept}.json')
        
        return JsonResponse({'success': True, 'files': files})
    except Exception as e:
        import traceback
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in list_merkle_files: {e}\n{traceback.format_exc()}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'files': {'employees': [], 'roots': []}
        }, status=500)

def sync_users_to_merkle(request):
    """
    API để sync users từ database vào Merkle tree
    Thêm tất cả users trong department vào Merkle tree (nếu chưa có)
    """
    from userauths.models import User, MerkleTree
    from userauths.merkle_utils import update_merkle_tree
    
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': 'Method not allowed'
        }, status=405)
    
    department = request.GET.get('department')
    
    if not department:
        return JsonResponse({
            'success': False,
            'error': 'Department is required'
        }, status=400)
    
    try:
        # Get all users in this department
        users = User.objects.filter(department=department)
        
        # Count users that need ZK commitment
        users_without_zk = users.filter(zk_commitment__isnull=True)
        synced_count = 0
        
        # For users without ZK commitment, we can't add them to Merkle tree
        # They need to register with ZK first
        if users_without_zk.exists():
            return JsonResponse({
                'success': False,
                'error': f'Có {users_without_zk.count()} users chưa có ZK commitment. Vui lòng đăng ký lại với ZK để thêm vào Merkle tree.',
                'users_without_zk': users_without_zk.count()
            }, status=400)
        
        # Update Merkle tree với tất cả users có ZK commitment
        merkle_tree = update_merkle_tree(department)
        
        # Count how many users are now in Merkle tree
        users_with_zk = users.filter(zk_commitment__isnull=False)
        synced_count = users_with_zk.count()
        
        return JsonResponse({
            'success': True,
            'message': f'Đã sync {synced_count} users vào Merkle tree cho department {department}',
            'synced_count': synced_count,
            'root': merkle_tree.root,
            'total_leaves': len(merkle_tree.leaves)
        })
    except Exception as e:
        import traceback
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error syncing users to Merkle tree: {e}\n{traceback.format_exc()}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

def refresh_merkle_tree(request):
    """
    API để refresh/update Merkle tree cho một department
    """
    from userauths.models import MerkleTree
    from userauths.merkle_utils import update_merkle_tree
    
    department = request.GET.get('department')
    
    if not department:
        return JsonResponse({
            'success': False,
            'error': 'Department is required'
        }, status=400)
    
    try:
        merkle_tree = update_merkle_tree(department)
        return JsonResponse({
            'success': True,
            'message': f'Merkle tree updated for {department}',
            'root': merkle_tree.root,
            'total_leaves': len(merkle_tree.leaves)
        })
    except Exception as e:
        import traceback
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error refreshing Merkle tree: {e}\n{traceback.format_exc()}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

def merkle_viewer_page(request):
    """
    Render trang xem Merkle tree data
    """
    return render(request, 'userauths/merkle_viewer.html')

def get_commitment(request):
    """
    API endpoint to get ZK commitment, role, and Merkle root for a user by email.
    Used during login to retrieve the commitment for proof generation.
    """
    if request.method == 'GET':
        email = request.GET.get('email', '').strip()
        
        if not email:
            return JsonResponse({
                'success': False,
                'message': 'Email is required'
            }, status=400)
        
        try:
            user = User.objects.get(email=email)
            
            if not user.zk_commitment:
                # User chưa có ZK commitment (đăng ký cũ hoặc chưa setup ZK)
                return JsonResponse({
                    'success': False,
                    'message': 'User chưa có ZK commitment. Vui lòng đăng nhập bằng phương thức thông thường.',
                    'has_zk': False
                }, status=404)
            
            # Get role/department
            role = user.department or None
            
            # Get Merkle root for this department
            merkle_root = '0'
            if role:
                from userauths.models import MerkleTree
                try:
                    merkle_tree = MerkleTree.objects.get(department=role)
                    merkle_root = merkle_tree.root
                except MerkleTree.DoesNotExist:
                    # Nếu chưa có Merkle tree, tạo mới
                    from userauths.merkle_utils import update_merkle_tree
                    merkle_tree = update_merkle_tree(role)
                    merkle_root = merkle_tree.root
            
            return JsonResponse({
                'success': True,
                'commitment': user.zk_commitment,
                'role': role,
                'merkle_root': merkle_root,
                'has_zk': True
            })
            
        except User.DoesNotExist:
            return JsonResponse({
                'success': False,
                'message': 'User không tồn tại'
            }, status=404)
    
    return JsonResponse({
        'success': False,
        'message': 'Method not allowed'
    }, status=405)