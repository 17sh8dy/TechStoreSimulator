#include "TSSSitter.h"
#include "TSSHumanAnimInstance.h"
#include "TSSHumanComponent.h"
#include "TSSTownDistrict.h"
#include "Animation/AnimSequence.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"

ATSSSitter::ATSSSitter()
{
	PrimaryActorTick.bCanEverTick = false;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Human = CreateDefaultSubobject<UTSSHumanComponent>(TEXT("Human"));
	Human->SetupAttachment(GetRootComponent());
	Human->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));   // the kit's meshes face +Y; the actor faces +X
}

void ATSSSitter::Sit(UAnimSequence* Clip)
{
	auto Pick = [](const TArray<FString>& V) { return V[FMath::RandRange(0, V.Num() - 1)]; };
	Human->Build(FMath::RandRange(1, UTSSHumanComponent::NumIdentities()), Pick(UTSSHumanComponent::Tops()), Pick(UTSSHumanComponent::Bottoms()), Pick(UTSSHumanComponent::Shoes()));
	Human->SetSpeed(0.f);
	Human->SetIdleClip(Clip);
}

int32 ATSSSitter::SeatPark(UWorld* World)
{
	UAnimSequence* Chat = UTSSHumanAnimInstance::LoadClip(TEXT("MH_AS_AS_BenchConversation3"));
	if (!World || !Chat) return 0;
	const FBox2D Park = ParkArea();
	TArray<AStaticMeshActor*> Benches;
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		const UStaticMesh* Mesh = It->GetStaticMeshComponent() ? It->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
		if (!Mesh || Mesh->GetName() != TEXT("SM_Bench") || !It->ActorHasTag(ATSSTownDistrict::ArtTownTag)) continue;
		if (Park.IsInside(FVector2D(It->GetActorLocation()))) Benches.Add(*It);
	}
	Benches.Sort([](const AStaticMeshActor& A, const AStaticMeshActor& B) { return A.GetActorLocation().X + A.GetActorLocation().Y < B.GetActorLocation().X + B.GetActorLocation().Y; });

	int32 Seated = 0;
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	for (int32 b = 0; b < Benches.Num(); ++b)
	{
		const AStaticMeshActor* Bench = Benches[b];
		// The bench's front (Blender +Y) is the actor's -Y in Unreal; the seat is 1.8 m long along its X.
		const FVector Out = -Bench->GetActorRightVector();
		const FVector Along = Bench->GetActorForwardVector();
		const int32 People = (b % 2 == 0) ? 2 : 1;   // pairs on every other bench
		for (int32 k = 0; k < People; ++k)
		{
			const float Slot = People == 2 ? (k == 0 ? -42.f : 42.f) : 0.f;
			const FVector At = Bench->GetActorLocation() + Along * Slot + Out * 6.f;
			if (ATSSSitter* S = World->SpawnActor<ATSSSitter>(ATSSSitter::StaticClass(), FTransform(Out.Rotation(), At), P))
			{
				S->Sit(Chat);
				++Seated;
			}
		}
	}
	return Seated;
}
